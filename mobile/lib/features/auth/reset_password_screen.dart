import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/backdrop.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../data/auth_repository.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

/// Shown after the reset link from the email opened the app: choose a new password.
class ResetPasswordScreen extends ConsumerStatefulWidget {
  const ResetPasswordScreen({super.key});

  @override
  ConsumerState<ResetPasswordScreen> createState() => _ResetPasswordScreenState();
}

class _ResetPasswordScreenState extends ConsumerState<ResetPasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _p1 = TextEditingController();
  final _p2 = TextEditingController();
  bool _busy = false;
  bool _hide = true;

  @override
  void dispose() {
    _p1.dispose();
    _p2.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final l = AppLocalizations.of(context);
    if (!(_form.currentState?.validate() ?? false)) return;
    setState(() => _busy = true);
    try {
      await ref.read(authRepositoryProvider).updatePassword(_p1.text);
      if (!mounted) return;
      showAppSnack(context, l.authPasswordChanged);
      ref.read(passwordRecoveryProvider.notifier).done();
      context.go('/');
    } on AuthFailureException catch (e) {
      if (mounted) {
        showAppSnack(context, e.kind == AuthFailure.network ? l.errorNetwork : l.authWeakPassword, error: true);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    InputDecoration deco(String hint) => InputDecoration(
          hintText: hint,
          prefixIcon: Icon(Icons.lock_outline_rounded, size: 20, color: t.textTertiary),
          suffixIcon: IconButton(
            tooltip: _hide ? l.authShowPassword : l.authHidePassword,
            icon: Icon(_hide ? Icons.visibility_outlined : Icons.visibility_off_outlined, color: t.textTertiary),
            onPressed: () => setState(() => _hide = !_hide),
          ),
        );
    return Scaffold(
      body: Backdrop(
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg, vertical: Space.xxl),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: Form(
                  key: _form,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Center(child: BrandMark(size: 64)),
                      const SizedBox(height: Space.lg),
                      Text(l.authNewPassword, textAlign: TextAlign.center, style: context.text.headlineSmall),
                      const SizedBox(height: Space.xs),
                      Text(l.authNewPasswordSub, textAlign: TextAlign.center, style: context.text.bodyMedium),
                      const SizedBox(height: Space.xxl),
                      AppCard(
                        padding: const EdgeInsetsDirectional.all(Space.xl),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            TextFormField(
                              controller: _p1,
                              obscureText: _hide,
                              textDirection: TextDirection.ltr,
                              style: context.text.bodyLarge,
                              decoration: deco(l.authPassword),
                              validator: (v) => (v ?? '').length < 8 ? l.authWeakPassword : null,
                            ),
                            const SizedBox(height: Space.md),
                            TextFormField(
                              controller: _p2,
                              obscureText: _hide,
                              textDirection: TextDirection.ltr,
                              style: context.text.bodyLarge,
                              decoration: deco(l.authRepeatPassword),
                              onFieldSubmitted: (_) => _save(),
                              validator: (v) => v != _p1.text ? l.authPasswordsDiffer : null,
                            ),
                            const SizedBox(height: Space.xl),
                            PrimaryButton(
                              label: l.authSavePassword,
                              icon: Icons.check_rounded,
                              loading: _busy,
                              onPressed: _busy ? null : _save,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
