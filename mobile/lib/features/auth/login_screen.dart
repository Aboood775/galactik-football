import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/backdrop.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../data/auth_repository.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

enum _Mode { signIn, signUp }

/// Sign in / create account. The router leaves this screen by itself once a session exists.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  _Mode _mode = _Mode.signIn;
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _form = GlobalKey<FormState>();
  bool _busy = false;
  bool _hide = true;
  String? _info;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  String _failure(AppLocalizations l, AuthFailure f) => switch (f) {
        AuthFailure.wrongCredentials => l.authWrong,
        AuthFailure.emailNotConfirmed => l.authNotConfirmed,
        AuthFailure.emailTaken => l.authEmailTaken,
        AuthFailure.weakPassword => l.authWeakPassword,
        AuthFailure.invalidEmail => l.authBadEmail,
        AuthFailure.rateLimited => l.authRateLimited,
        AuthFailure.network => l.errorNetwork,
        AuthFailure.unknown => l.errorServer,
      };

  Future<void> _submit() async {
    final l = AppLocalizations.of(context);
    if (!(_form.currentState?.validate() ?? false)) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _info = null;
    });
    final auth = ref.read(authRepositoryProvider);
    try {
      if (_mode == _Mode.signIn) {
        await auth.signIn(_email.text, _password.text);
      } else {
        final r = await auth.signUp(_name.text, _email.text, _password.text);
        if (r == SignUpResult.confirmEmail && mounted) {
          setState(() {
            _mode = _Mode.signIn;
            _info = l.authCheckEmail(_email.text.trim());
          });
        }
      }
    } on AuthFailureException catch (e) {
      if (mounted) showAppSnack(context, _failure(l, e.kind), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _forgot() async {
    final l = AppLocalizations.of(context);
    if (!_email.text.contains('@')) {
      showAppSnack(context, l.authEnterEmailFirst, error: true);
      return;
    }
    try {
      await ref.read(authRepositoryProvider).resetPassword(_email.text);
      if (mounted) setState(() => _info = l.authResetSent(_email.text.trim()));
    } on AuthFailureException catch (e) {
      if (mounted) showAppSnack(context, _failure(l, e.kind), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final signUp = _mode == _Mode.signUp;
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
                      const Center(child: BrandMark(size: 72)),
                      const SizedBox(height: Space.lg),
                      Text(l.appTitle, textAlign: TextAlign.center, style: context.text.headlineSmall),
                      const SizedBox(height: Space.xs),
                      Text(signUp ? l.authSignUpSub : l.authSignInSub,
                          textAlign: TextAlign.center, style: context.text.bodyMedium),
                      const SizedBox(height: Space.xxl),
                      AppCard(
                        padding: const EdgeInsetsDirectional.all(Space.xl),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Row(children: [
                              Expanded(
                                child: AppChip(
                                  label: l.authSignIn,
                                  selected: !signUp,
                                  onTap: () => setState(() => _mode = _Mode.signIn),
                                ),
                              ),
                              const SizedBox(width: Space.sm),
                              Expanded(
                                child: AppChip(
                                  label: l.authSignUp,
                                  selected: signUp,
                                  onTap: () => setState(() => _mode = _Mode.signUp),
                                ),
                              ),
                            ]),
                            const SizedBox(height: Space.xl),
                            AnimatedSize(
                              duration: Motion.normal,
                              curve: Motion.curve,
                              child: signUp
                                  ? Padding(
                                      padding: const EdgeInsetsDirectional.only(bottom: Space.md),
                                      child: _Field(
                                        controller: _name,
                                        hint: l.authName,
                                        icon: Icons.person_outline_rounded,
                                        validator: (v) => (v ?? '').trim().length < 2 ? l.authNameRequired : null,
                                      ),
                                    )
                                  : const SizedBox(width: double.infinity),
                            ),
                            _Field(
                              controller: _email,
                              hint: l.authEmail,
                              icon: Icons.alternate_email_rounded,
                              keyboard: TextInputType.emailAddress,
                              ltr: true,
                              validator: (v) => RegExp(r'^\S+@\S+\.\S+$').hasMatch((v ?? '').trim()) ? null : l.authBadEmail,
                            ),
                            const SizedBox(height: Space.md),
                            _Field(
                              controller: _password,
                              hint: l.authPassword,
                              icon: Icons.lock_outline_rounded,
                              obscure: _hide,
                              ltr: true,
                              onSubmit: _submit,
                              suffix: IconButton(
                                tooltip: _hide ? l.authShowPassword : l.authHidePassword,
                                icon: Icon(_hide ? Icons.visibility_outlined : Icons.visibility_off_outlined, color: t.textTertiary),
                                onPressed: () => setState(() => _hide = !_hide),
                              ),
                              validator: (v) => (v ?? '').length < 8 ? l.authWeakPassword : null,
                            ),
                            if (!signUp)
                              Align(
                                alignment: AlignmentDirectional.centerEnd,
                                child: TextButton(
                                  onPressed: _busy ? null : _forgot,
                                  child: Text(l.authForgot, style: context.text.labelMedium?.copyWith(color: t.brand)),
                                ),
                              )
                            else
                              const SizedBox(height: Space.lg),
                            if (_info != null) ...[
                              Container(
                                padding: const EdgeInsetsDirectional.all(Space.md),
                                decoration: BoxDecoration(color: t.brandSoft, borderRadius: BorderRadius.circular(Radii.md)),
                                child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                  Icon(Icons.mark_email_read_outlined, size: 20, color: t.brand),
                                  const SizedBox(width: Space.sm),
                                  Expanded(child: Text(_info!, style: context.text.bodyMedium?.copyWith(color: t.text))),
                                ]),
                              ),
                              const SizedBox(height: Space.lg),
                            ],
                            PrimaryButton(
                              label: signUp ? l.authCreate : l.authSignIn,
                              icon: signUp ? Icons.person_add_alt_rounded : Icons.login_rounded,
                              loading: _busy,
                              onPressed: _busy ? null : _submit,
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

class _Field extends StatelessWidget {
  const _Field({
    required this.controller,
    required this.hint,
    required this.icon,
    this.validator,
    this.keyboard,
    this.obscure = false,
    this.ltr = false,
    this.suffix,
    this.onSubmit,
  });

  final TextEditingController controller;
  final String hint;
  final IconData icon;
  final String? Function(String?)? validator;
  final TextInputType? keyboard;
  final bool obscure;
  final bool ltr;
  final Widget? suffix;
  final VoidCallback? onSubmit;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return TextFormField(
      controller: controller,
      validator: validator,
      keyboardType: keyboard,
      obscureText: obscure,
      autocorrect: false,
      enableSuggestions: !obscure,
      textDirection: ltr ? TextDirection.ltr : null,
      textInputAction: onSubmit == null ? TextInputAction.next : TextInputAction.done,
      onFieldSubmitted: onSubmit == null ? null : (_) => onSubmit!(),
      style: context.text.bodyLarge,
      decoration: InputDecoration(
        hintText: hint,
        prefixIcon: Icon(icon, size: 20, color: t.textTertiary),
        suffixIcon: suffix,
        errorStyle: context.text.bodySmall?.copyWith(color: t.error),
      ),
    );
  }
}
