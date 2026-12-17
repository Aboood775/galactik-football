import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_localizations/flutter_localizations.dart' show GlobalWidgetsLocalizations;
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'core/theme/app_theme.dart';
import 'core/theme/tokens.dart';
import 'core/widgets/nav_shell.dart';
import 'data/auth_repository.dart';
import 'features/account/account_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/auth/reset_password_screen.dart';
import 'features/home/home_screen.dart';
import 'features/matches/matches_screen.dart';
import 'features/player/player_screen.dart';
import 'features/processing/processing_screen.dart';
import 'features/report/report_screen.dart';
import 'features/results/results_screen.dart';
import 'features/splash/splash_screen.dart';
import 'features/stats/stats_screen.dart';
import 'features/upload/upload_screen.dart';
import 'l10n/gen/app_localizations.dart';
import 'state/providers.dart';

/// Fade + slight rise, 280 ms easeOutCubic: the page transition for every route.
CustomTransitionPage<void> _page(GoRouterState s, Widget child) => CustomTransitionPage<void>(
      key: s.pageKey,
      child: child,
      transitionDuration: Motion.normal,
      reverseTransitionDuration: Motion.fast,
      transitionsBuilder: (context, a, _, child) {
        final c = CurvedAnimation(parent: a, curve: Motion.curve);
        return FadeTransition(
          opacity: c,
          child: SlideTransition(position: Tween(begin: const Offset(0, 0.03), end: Offset.zero).animate(c), child: child),
        );
      },
    );

final routerProvider = Provider<GoRouter>((ref) {
  // re-run the redirect whenever the user signs in or out
  final authChanged = ValueNotifier(0);
  ref.listen(authStateProvider, (_, _) => authChanged.value++);
  ref.listen(passwordRecoveryProvider, (_, _) => authChanged.value++);
  ref.onDispose(authChanged.dispose);
  final auth = ref.read(authRepositoryProvider);
  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: authChanged,
    redirect: (context, state) {
      if (!kAuthConfigured) return null;
      final at = state.matchedLocation;
      final signedIn = auth.session != null;
      if (at == '/splash') return null;
      if (!signedIn && at != '/login') return '/login';
      final recovering = ref.read(passwordRecoveryProvider);
      if (signedIn && recovering && at != '/reset-password') return '/reset-password';
      if (signedIn && (at == '/login' || (at == '/reset-password' && !recovering))) return '/';
      return null;
    },
    routes: [
      GoRoute(path: '/splash', pageBuilder: (c, s) => _page(s, const SplashScreen())),
      GoRoute(path: '/login', pageBuilder: (c, s) => _page(s, const LoginScreen())),
      GoRoute(path: '/reset-password', pageBuilder: (c, s) => _page(s, const ResetPasswordScreen())),
      StatefulShellRoute.indexedStack(
        builder: (c, s, shell) => NavShell(shell: shell),
        branches: [
          StatefulShellBranch(routes: [GoRoute(path: '/', builder: (c, s) => const HomeScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/matches', builder: (c, s) => const MatchesScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/stats', builder: (c, s) => const StatsScreen())]),
          StatefulShellBranch(routes: [GoRoute(path: '/account', builder: (c, s) => const AccountScreen())]),
        ],
      ),
      GoRoute(path: '/upload', pageBuilder: (c, s) => _page(s, const UploadScreen())),
      GoRoute(
        path: '/match/:id',
        pageBuilder: (c, s) => _page(s, ResultsScreen(jobId: s.pathParameters['id']!)),
        routes: [
          GoRoute(path: 'processing', pageBuilder: (c, s) => _page(s, ProcessingScreen(jobId: s.pathParameters['id']!))),
          GoRoute(path: 'report', pageBuilder: (c, s) => _page(s, ReportScreen(jobId: s.pathParameters['id']!))),
          GoRoute(
            path: 'player/:pid',
            pageBuilder: (c, s) => _page(
              s,
              PlayerScreen(jobId: s.pathParameters['id']!, playerId: int.tryParse(s.pathParameters['pid']!) ?? -1),
            ),
          ),
        ],
      ),
    ],
  );
});

class GalactikApp extends ConsumerWidget {
  const GalactikApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(settingsProvider);
    return MaterialApp.router(
      onGenerateTitle: (c) => AppLocalizations.of(c).appTitle,
      debugShowCheckedModeBanner: false,
      routerConfig: ref.watch(routerProvider),
      locale: s.locale,
      supportedLocales: AppLocalizations.supportedLocales,
      // material_ui has its own MaterialLocalizations type: its delegate must be used,
      // not the deprecated one from flutter_localizations that gen-l10n lists.
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ],
      themeMode: s.themeMode,
      theme: buildTheme(AppTokens.light()),
      darkTheme: buildTheme(AppTokens.dark()),
      themeAnimationDuration: Motion.normal,
      themeAnimationCurve: Motion.curve,
    );
  }
}
