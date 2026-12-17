import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/backdrop.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

/// Server address, language and appearance.
class AccountScreen extends ConsumerStatefulWidget {
  const AccountScreen({super.key});

  @override
  ConsumerState<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends ConsumerState<AccountScreen> {
  late final _server = TextEditingController(text: ref.read(settingsProvider).serverUrl);
  bool? _online;
  bool _testing = false;

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  Future<void> _saveAndTest() async {
    final l = AppLocalizations.of(context);
    setState(() => _testing = true);
    await ref.read(settingsProvider.notifier).setServer(_server.text);
    ref.invalidate(jobsProvider);
    final ok = await ref.read(repositoryProvider).ping();
    if (!mounted) return;
    setState(() {
      _online = ok;
      _testing = false;
    });
    showAppSnack(context, ok ? l.connected : l.notConnected, error: !ok);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final s = ref.watch(settingsProvider);
    final notifier = ref.read(settingsProvider.notifier);
    return SafeArea(
      bottom: false,
      child: ListView(
        padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.lg, Space.lg, kNavClearance),
        children: [
          Text(l.accountTitle, style: context.text.headlineMedium),
          SectionHeader(title: l.server),
          AppCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(l.serverHelp, style: context.text.bodyMedium),
              const SizedBox(height: Space.md),
              TextField(
                controller: _server,
                keyboardType: TextInputType.url,
                textDirection: TextDirection.ltr,
                autocorrect: false,
                style: context.text.bodyLarge,
                decoration: InputDecoration(
                  hintText: defaultServerUrl(),
                  suffixIcon: _online == null
                      ? null
                      : Icon(_online! ? Icons.check_circle_rounded : Icons.error_rounded, color: _online! ? t.brand : t.error),
                ),
                onSubmitted: (_) => _saveAndTest(),
              ),
              const SizedBox(height: Space.md),
              SecondaryButton(
                label: _testing ? '…' : '${l.save} · ${l.testConnection}',
                icon: Icons.wifi_tethering_rounded,
                onPressed: _testing ? () {} : _saveAndTest,
              ),
            ]),
          ),
          SectionHeader(title: l.language),
          Row(children: [
            Expanded(child: AppChip(label: 'العربية', selected: s.locale?.languageCode == 'ar', onTap: () => notifier.setLocale(const Locale('ar')))),
            const SizedBox(width: Space.sm),
            Expanded(child: AppChip(label: 'English', selected: s.locale?.languageCode == 'en', onTap: () => notifier.setLocale(const Locale('en')))),
          ]),
          SectionHeader(title: l.theme),
          Row(children: [
            Expanded(child: AppChip(label: l.themeDark, selected: s.themeMode == ThemeMode.dark, onTap: () => notifier.setTheme(ThemeMode.dark))),
            const SizedBox(width: Space.sm),
            Expanded(child: AppChip(label: l.themeLight, selected: s.themeMode == ThemeMode.light, onTap: () => notifier.setTheme(ThemeMode.light))),
            const SizedBox(width: Space.sm),
            Expanded(child: AppChip(label: l.themeSystem, selected: s.themeMode == ThemeMode.system, onTap: () => notifier.setTheme(ThemeMode.system))),
          ]),
          SectionHeader(title: l.about),
          AppCard(
            child: Row(children: [
              const BrandMark(size: 48),
              const SizedBox(width: Space.lg),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(l.appTitle, style: context.text.titleMedium),
                  const SizedBox(height: 2),
                  Text(l.aboutBody, style: context.text.bodySmall),
                ]),
              ),
            ]),
          ),
        ],
      ),
    );
  }
}
