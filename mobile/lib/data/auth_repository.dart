import 'package:supabase_flutter/supabase_flutter.dart';

/// Project URL + publishable key come from `--dart-define-from-file=supabase.json`
/// (gitignored). Without them the app runs without sign-in (local development).
const kSupabaseUrl = String.fromEnvironment('SUPABASE_URL');
const kSupabaseKey = String.fromEnvironment('SUPABASE_KEY');
bool get kAuthConfigured => kSupabaseUrl.isNotEmpty && kSupabaseKey.isNotEmpty;

/// Marks accounts that use this app; the server refuses other apps' users on the shared
/// project. Set at sign-up, and added at sign-in to an account first made by another app.
const kAppTag = 'galactik-football';
const kAppFlag = 'galactik_football';

/// Where the password reset email sends the user: opens this app (Android intent filter).
/// Must be listed in Supabase > Authentication > URL Configuration > Redirect URLs.
const kResetRedirect = 'io.galactik.football://reset-password';

/// Why signing in failed, so the UI can say it in the user's language.
enum AuthFailure { wrongCredentials, emailNotConfirmed, emailTaken, weakPassword, invalidEmail, rateLimited, network, unknown }

class AuthFailureException implements Exception {
  const AuthFailureException(this.kind);
  final AuthFailure kind;
}

enum SignUpResult { signedIn, confirmEmail }

class AuthRepository {
  GoTrueClient get _auth => Supabase.instance.client.auth;

  Session? get session => kAuthConfigured ? _auth.currentSession : null;
  User? get user => kAuthConfigured ? _auth.currentUser : null;
  String? get accessToken => session?.accessToken;
  String? get displayName {
    final u = user;
    if (u == null) return null;
    final n = '${u.userMetadata?['name'] ?? ''}'.trim();
    return n.isNotEmpty ? n : u.email?.split('@').first;
  }

  Stream<AuthState> changes() => _auth.onAuthStateChange;

  Future<void> signIn(String email, String password) => _guard(() async {
        await _auth.signInWithPassword(email: email.trim(), password: password);
        await ensureAppFlag();
      });

  /// An account first made by another app on the shared project gets this app's mark,
  /// then a fresh token that carries it (the server reads it from the token). Runs at
  /// sign-in and at every start, so older sessions are fixed too.
  Future<void> ensureAppFlag() async {
    if (!kAuthConfigured || _auth.currentUser == null) return;
    if (_auth.currentUser!.userMetadata?[kAppFlag] == true) return;
    try {
      await _auth.updateUser(UserAttributes(data: {kAppFlag: true}));
      await _auth.refreshSession();
    } catch (_) {
      // offline: try again next start
    }
  }

  Future<SignUpResult> signUp(String name, String email, String password) async {
    late AuthResponse r;
    await _guard(() async {
      r = await _auth.signUp(
        email: email.trim(),
        password: password,
        data: {'app': kAppTag, kAppFlag: true, 'name': name.trim()},
      );
    });
    // Supabase answers an existing email with a user that has no identities (and sends no
    // email), so nobody can probe which emails exist. Tell the user to sign in instead.
    if (r.user != null && (r.user!.identities?.isEmpty ?? false)) {
      throw const AuthFailureException(AuthFailure.emailTaken);
    }
    return r.session != null ? SignUpResult.signedIn : SignUpResult.confirmEmail;
  }

  Future<void> resetPassword(String email) =>
      _guard(() => _auth.resetPasswordForEmail(email.trim(), redirectTo: kResetRedirect));

  /// Sets a new password for the signed-in user (after opening the reset link).
  Future<void> updatePassword(String password) =>
      _guard(() => _auth.updateUser(UserAttributes(password: password)));

  Future<void> signOut() => _auth.signOut();

  Future<void> _guard(Future<void> Function() f) async {
    try {
      await f();
    } on AuthException catch (e) {
      throw AuthFailureException(_map(e));
    } catch (_) {
      throw const AuthFailureException(AuthFailure.network);
    }
  }

  AuthFailure _map(AuthException e) {
    final code = e.code ?? '';
    final msg = e.message.toLowerCase();
    if (code == 'invalid_credentials' || msg.contains('invalid login')) return AuthFailure.wrongCredentials;
    if (code == 'email_not_confirmed' || msg.contains('not confirmed')) return AuthFailure.emailNotConfirmed;
    if (code == 'user_already_exists' || code == 'email_exists' || msg.contains('already registered')) {
      return AuthFailure.emailTaken;
    }
    if (code == 'weak_password' || msg.contains('password')) return AuthFailure.weakPassword;
    if (code == 'email_address_invalid' || msg.contains('email')) return AuthFailure.invalidEmail;
    if (code.contains('rate_limit') || e.statusCode == '429') return AuthFailure.rateLimited;
    return AuthFailure.unknown;
  }
}
