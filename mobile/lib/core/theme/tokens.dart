import 'package:material_ui/material_ui.dart';

/// Spacing scale (multiples of 4). Nothing else is used for gaps or padding.
abstract final class Space {
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double xl = 20;
  static const double xxl = 24;
  static const double xxxl = 32;
}

/// Corner radii: small chips, inputs, cards, pills.
abstract final class Radii {
  static const double sm = 10;
  static const double md = 14;
  static const double lg = 20;
  static const double pill = 999;
}

/// Motion: short, eased, never decorative only.
abstract final class Motion {
  static const Duration fast = Duration(milliseconds: 200);
  static const Duration normal = Duration(milliseconds: 280);
  static const Duration slow = Duration(milliseconds: 350);
  static const Curve curve = Curves.easeOutCubic;
}

/// Minimum touch target.
const double kTouchTarget = 44;

/// Every colour of the app. Widgets read colours only from here (`context.tokens`).
///
/// Text, borders and surfaces are derived from the text / brand colour with alpha, so they
/// stay in harmony instead of using unrelated greys.
@immutable
class AppTokens extends ThemeExtension<AppTokens> {
  const AppTokens({
    required this.background,
    required this.backgroundGlow,
    required this.surface1,
    required this.surface2,
    required this.surface3,
    required this.border,
    required this.borderStrong,
    required this.text,
    required this.textSecondary,
    required this.textTertiary,
    required this.textDisabled,
    required this.brand,
    required this.onBrand,
    required this.brandSoft,
    required this.accent,
    required this.accentSoft,
    required this.team0,
    required this.team1,
    required this.ok,
    required this.error,
    required this.errorSoft,
    required this.card,
    required this.sheet,
    required this.nav,
    required this.shadow,
    required this.pitchLine,
    required this.pitch,
    required this.isDark,
  });

  final Color background;
  final Color backgroundGlow;
  final Color surface1;
  final Color surface2;
  final Color surface3;
  final Color border;
  final Color borderStrong;
  final Color text;
  final Color textSecondary;
  final Color textTertiary;
  final Color textDisabled;
  final Color brand;
  final Color onBrand;
  final Color brandSoft;
  final Color accent;
  final Color accentSoft;
  final Color team0;
  final Color team1;
  final Color ok;
  final Color error;
  final Color errorSoft;
  final Color card;
  final Color sheet;
  final Color nav;
  final Color shadow;
  final Color pitchLine;
  final Color pitch;
  final bool isDark;

  Color team(int t) => t == 0 ? team0 : (t == 1 ? team1 : textTertiary);

  /// Two-layer depth: a close hairline-like shadow and a soft wide one, tinted with brand.
  List<BoxShadow> get elevation => [
        BoxShadow(color: shadow.withValues(alpha: isDark ? 0.35 : 0.06), blurRadius: 2, offset: const Offset(0, 1)),
        BoxShadow(color: shadow.withValues(alpha: isDark ? 0.28 : 0.10), blurRadius: 28, offset: const Offset(0, 12)),
      ];

  static AppTokens dark() {
    const text = Color(0xFFECF3EF);
    const brand = Color(0xFF16C784);
    return AppTokens(
      background: const Color(0xFF0D1311),
      backgroundGlow: brand.withValues(alpha: 0.10),
      surface1: const Color(0xFF141C19),
      surface2: text.withValues(alpha: 0.05),
      surface3: text.withValues(alpha: 0.09),
      border: text.withValues(alpha: 0.07),
      borderStrong: text.withValues(alpha: 0.13),
      text: text,
      textSecondary: text.withValues(alpha: 0.72),
      textTertiary: text.withValues(alpha: 0.52),
      textDisabled: text.withValues(alpha: 0.32),
      brand: brand,
      onBrand: const Color(0xFF06120D),
      brandSoft: brand.withValues(alpha: 0.14),
      accent: const Color(0xFFFFB020),
      accentSoft: const Color(0xFFFFB020).withValues(alpha: 0.14),
      team0: const Color(0xFF4DA3FF),
      team1: const Color(0xFFFF5D8F),
      ok: brand,
      error: const Color(0xFFFF6B6B),
      errorSoft: const Color(0xFFFF6B6B).withValues(alpha: 0.14),
      card: const Color(0xFF141C19),
      sheet: const Color(0xFF16201C),
      nav: const Color(0xF0141C19),
      shadow: const Color(0xFF000000),
      pitchLine: text.withValues(alpha: 0.05),
      pitch: const Color(0xFF12201A),
      isDark: true,
    );
  }

  static AppTokens light() {
    const text = Color(0xFF0F1A15);
    const brand = Color(0xFF0A8A5A);
    return AppTokens(
      background: const Color(0xFFF4F6F3),
      backgroundGlow: brand.withValues(alpha: 0.07),
      surface1: const Color(0xFFFFFFFF),
      surface2: text.withValues(alpha: 0.04),
      surface3: text.withValues(alpha: 0.07),
      border: text.withValues(alpha: 0.07),
      borderStrong: text.withValues(alpha: 0.12),
      text: text,
      textSecondary: text.withValues(alpha: 0.70),
      textTertiary: text.withValues(alpha: 0.52),
      textDisabled: text.withValues(alpha: 0.32),
      brand: brand,
      onBrand: const Color(0xFFFFFFFF),
      brandSoft: brand.withValues(alpha: 0.10),
      accent: const Color(0xFFB86E00),
      accentSoft: const Color(0xFFB86E00).withValues(alpha: 0.10),
      team0: const Color(0xFF2F7FD8),
      team1: const Color(0xFFD93C6E),
      ok: brand,
      error: const Color(0xFFD64545),
      errorSoft: const Color(0xFFD64545).withValues(alpha: 0.10),
      card: const Color(0xFFFFFFFF),
      sheet: const Color(0xFFFFFFFF),
      nav: const Color(0xF5FFFFFF),
      shadow: const Color(0xFF0A3D28),
      pitchLine: text.withValues(alpha: 0.045),
      pitch: const Color(0xFFE6F2EA),
      isDark: false,
    );
  }

  @override
  AppTokens copyWith() => this;

  @override
  AppTokens lerp(ThemeExtension<AppTokens>? other, double t) {
    if (other is! AppTokens) return this;
    Color l(Color a, Color b) => Color.lerp(a, b, t)!;
    return AppTokens(
      background: l(background, other.background),
      backgroundGlow: l(backgroundGlow, other.backgroundGlow),
      surface1: l(surface1, other.surface1),
      surface2: l(surface2, other.surface2),
      surface3: l(surface3, other.surface3),
      border: l(border, other.border),
      borderStrong: l(borderStrong, other.borderStrong),
      text: l(text, other.text),
      textSecondary: l(textSecondary, other.textSecondary),
      textTertiary: l(textTertiary, other.textTertiary),
      textDisabled: l(textDisabled, other.textDisabled),
      brand: l(brand, other.brand),
      onBrand: l(onBrand, other.onBrand),
      brandSoft: l(brandSoft, other.brandSoft),
      accent: l(accent, other.accent),
      accentSoft: l(accentSoft, other.accentSoft),
      team0: l(team0, other.team0),
      team1: l(team1, other.team1),
      ok: l(ok, other.ok),
      error: l(error, other.error),
      errorSoft: l(errorSoft, other.errorSoft),
      card: l(card, other.card),
      sheet: l(sheet, other.sheet),
      nav: l(nav, other.nav),
      shadow: l(shadow, other.shadow),
      pitchLine: l(pitchLine, other.pitchLine),
      pitch: l(pitch, other.pitch),
      isDark: t < 0.5 ? isDark : other.isDark,
    );
  }
}

extension TokensX on BuildContext {
  AppTokens get tokens => Theme.of(this).extension<AppTokens>()!;
  TextTheme get text => Theme.of(this).textTheme;
}
