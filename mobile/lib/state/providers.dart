import 'package:app_links/app_links.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:supabase_flutter/supabase_flutter.dart' show AuthChangeEvent, AuthState;

import '../data/api_client.dart';
import '../data/auth_repository.dart';
import '../data/discovery.dart';
import '../data/matches_repository.dart';
import '../data/models.dart';

/// Set in main() before runApp, so settings are ready on the first frame.
final prefsProvider = Provider<SharedPreferences>((_) => throw UnimplementedError());

class AppSettings {
  const AppSettings({required this.serverUrl, required this.locale, required this.themeMode});
  final String serverUrl;
  final Locale? locale;
  final ThemeMode themeMode;

  AppSettings copyWith({String? serverUrl, Locale? locale, bool clearLocale = false, ThemeMode? themeMode}) =>
      AppSettings(
        serverUrl: serverUrl ?? this.serverUrl,
        locale: clearLocale ? null : (locale ?? this.locale),
        themeMode: themeMode ?? this.themeMode,
      );
}

/// The laptop running `cli.py serve`. A phone on USB reaches it at 127.0.0.1 after
/// `adb reverse tcp:8000 tcp:8000`; on the same Wi-Fi, set the laptop's address in Account.
/// The hosted web page reads its server from `server.json` next to it (set in main), so a new
/// tunnel address needs no rebuild; `--dart-define=API_URL=` is the build-time fallback.
String? hostedServerUrl;
String defaultServerUrl() =>
    hostedServerUrl ?? const String.fromEnvironment('API_URL', defaultValue: 'http://127.0.0.1:8000');

class SettingsNotifier extends Notifier<AppSettings> {
  static const _kServer = 'server_url', _kLocale = 'locale', _kTheme = 'theme_mode';

  @override
  AppSettings build() {
    final p = ref.watch(prefsProvider);
    final lang = p.getString(_kLocale);
    return AppSettings(
      serverUrl: p.getString(_kServer) ?? defaultServerUrl(),
      locale: lang == null ? const Locale('ar') : Locale(lang),
      themeMode: ThemeMode.values.firstWhere(
        (m) => m.name == p.getString(_kTheme),
        orElse: () => ThemeMode.dark,
      ),
    );
  }

  Future<void> setServer(String url) async {
    final clean = url.trim();
    await ref.read(prefsProvider).setString(_kServer, clean);
    state = state.copyWith(serverUrl: clean);
  }

  Future<void> setLocale(Locale l) async {
    await ref.read(prefsProvider).setString(_kLocale, l.languageCode);
    state = state.copyWith(locale: l);
  }

  Future<void> setTheme(ThemeMode m) async {
    await ref.read(prefsProvider).setString(_kTheme, m.name);
    state = state.copyWith(themeMode: m);
  }
}

final settingsProvider = NotifierProvider<SettingsNotifier, AppSettings>(SettingsNotifier.new);

/// Makes sure the app talks to a reachable laptop: keeps the saved address if it answers,
/// otherwise looks for the laptop on the Wi-Fi and switches to it. Returns true if connected.
Future<bool> ensureServer(Ref ref) async {
  if (await ref.read(repositoryProvider).ping()) return true;
  if (!kCanDiscover) return false;
  final found = await discoverServers();
  if (found.isEmpty) return false;
  await ref.read(settingsProvider.notifier).setServer(found.first.url);
  ref.invalidate(jobsProvider);
  return true;
}

final autoConnectProvider = FutureProvider<bool>((ref) => ensureServer(ref));

final authRepositoryProvider = Provider<AuthRepository>((_) => AuthRepository());

/// Sign-in changes (sign in, sign out, token refresh). Empty when sign-in is not configured.
final authStateProvider = StreamProvider<AuthState>((ref) {
  if (!kAuthConfigured) return const Stream.empty();
  return ref.watch(authRepositoryProvider).changes();
});

/// True after the user opened a password reset link: the router shows the new-password screen.
class PasswordRecovery extends Notifier<bool> {
  @override
  bool build() {
    ref.listen(authStateProvider, (_, next) {
      if (next.value?.event == AuthChangeEvent.passwordRecovery) state = true;
    });
    // the reset link itself (PKCE links carry only a code, no "recovery" type): Supabase
    // signs the user in from it, this marks that a new password must be chosen
    if (kAuthConfigured) {
      final links = AppLinks();
      bool isReset(Uri? u) => u?.host == 'reset-password';
      links.getInitialLink().then((u) {
        if (isReset(u)) state = true;
      });
      final sub = links.uriLinkStream.listen((u) {
        if (isReset(u)) state = true;
      });
      ref.onDispose(sub.cancel);
    }
    return false;
  }

  void start() => state = true;
  void done() => state = false;
}

final passwordRecoveryProvider = NotifierProvider<PasswordRecovery, bool>(PasswordRecovery.new);

final repositoryProvider = Provider<MatchesRepository>((ref) {
  final url = ref.watch(settingsProvider.select((s) => s.serverUrl));
  final auth = ref.watch(authRepositoryProvider);
  ref.watch(authStateProvider); // a new user = new data
  return MatchesRepository(ApiClient(url, token: () => auth.accessToken));
});

final jobsProvider = FutureProvider<List<Job>>((ref) => ref.watch(repositoryProvider).all());

final jobProvider = StreamProvider.family<Job, String>(
  (ref, id) => ref.watch(repositoryProvider).watch(id),
);

final statsProvider = FutureProvider.family<MatchStats, String>(
  (ref, id) => ref.watch(repositoryProvider).stats(id),
);

final reportProvider = FutureProvider.family<String, ({String id, String lang})>(
  (ref, a) => ref.watch(repositoryProvider).report(a.id, a.lang),
);

/// Latest finished match with its stats, for the home card.
final latestMatchProvider = FutureProvider<({Job job, MatchStats stats})?>((ref) async {
  final jobs = await ref.watch(jobsProvider.future);
  final done = jobs.where((j) => j.status == JobStatus.done).toList();
  if (done.isEmpty) return null;
  final stats = await ref.watch(statsProvider(done.first.id).future);
  return (job: done.first, stats: stats);
});

class PeriodSummary {
  const PeriodSummary({
    required this.matches,
    required this.distanceKm,
    required this.sprints,
    required this.avgPossessionTeam0,
    required this.fastest,
  });
  final int matches;
  final double distanceKm;
  final int sprints;
  final double? avgPossessionTeam0;

  /// (match, player) pairs with the highest top speeds, fastest first.
  final List<({Job job, PlayerStat player})> fastest;
}

Future<PeriodSummary> _summarize(Ref ref, List<Job> jobs) async {
  var dist = 0.0, sprints = 0;
  final poss = <double>[];
  final fast = <({Job job, PlayerStat player})>[];
  for (final j in jobs) {
    try {
      final s = await ref.watch(statsProvider(j.id).future);
      for (final t in s.teams) {
        dist += (t.distanceM ?? 0) / 1000;
        sprints += t.sprints ?? 0;
      }
      if (s.teams[0].possession != null) poss.add(s.teams[0].possession!);
      for (final p in s.mainPlayers) {
        if (p.topSpeed != null) fast.add((job: j, player: p));
      }
    } on ApiException {
      continue; // one broken match should not hide the others
    }
  }
  fast.sort((a, b) => b.player.topSpeed!.compareTo(a.player.topSpeed!));
  return PeriodSummary(
    matches: jobs.length,
    distanceKm: dist,
    sprints: sprints,
    avgPossessionTeam0: poss.isEmpty ? null : poss.reduce((a, b) => a + b) / poss.length,
    fastest: fast.take(5).toList(),
  );
}

final weekSummaryProvider = FutureProvider<PeriodSummary>((ref) async {
  final jobs = await ref.watch(jobsProvider.future);
  final since = DateTime.now().subtract(const Duration(days: 7));
  return _summarize(ref, jobs.where((j) => j.status == JobStatus.done && j.createdAt.isAfter(since)).toList());
});

final allTimeSummaryProvider = FutureProvider<PeriodSummary>((ref) async {
  final jobs = await ref.watch(jobsProvider.future);
  return _summarize(ref, jobs.where((j) => j.status == JobStatus.done).toList());
});
