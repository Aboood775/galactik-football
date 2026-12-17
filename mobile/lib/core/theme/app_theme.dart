import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

import 'tokens.dart';

/// IBM Plex Sans Arabic: one family for Arabic and Latin, technical but warm, with clear
/// tabular-looking digits for stats. A limited type scale; headings medium weight, tight.
ThemeData buildTheme(AppTokens t) {
  final base = ThemeData(
    brightness: t.isDark ? Brightness.dark : Brightness.light,
    useMaterial3: true,
  );
  final family = GoogleFonts.ibmPlexSansArabic().fontFamily;
  TextStyle s(double size, FontWeight w, Color c, {double ls = 0, double h = 1.35}) =>
      TextStyle(fontFamily: family, fontSize: size, fontWeight: w, color: c, letterSpacing: ls, height: h);

  final text = TextTheme(
    displaySmall: s(34, FontWeight.w600, t.text, ls: -0.8, h: 1.1),
    headlineMedium: s(26, FontWeight.w600, t.text, ls: -0.5, h: 1.2),
    headlineSmall: s(22, FontWeight.w600, t.text, ls: -0.4, h: 1.25),
    titleLarge: s(18, FontWeight.w600, t.text, ls: -0.2),
    titleMedium: s(16, FontWeight.w600, t.text),
    titleSmall: s(14, FontWeight.w600, t.text),
    bodyLarge: s(16, FontWeight.w400, t.text, h: 1.6),
    bodyMedium: s(14, FontWeight.w400, t.textSecondary, h: 1.55),
    bodySmall: s(12, FontWeight.w400, t.textTertiary, h: 1.45),
    labelLarge: s(15, FontWeight.w600, t.text),
    labelMedium: s(13, FontWeight.w500, t.textSecondary),
    labelSmall: s(11, FontWeight.w500, t.textTertiary, ls: 0.2),
  );

  return base.copyWith(
    scaffoldBackgroundColor: t.background,
    canvasColor: t.background,
    colorScheme: base.colorScheme.copyWith(
      primary: t.brand,
      onPrimary: t.onBrand,
      secondary: t.accent,
      surface: t.surface1,
      onSurface: t.text,
      error: t.error,
    ),
    textTheme: text,
    extensions: [t],
    splashFactory: InkSparkle.splashFactory,
    highlightColor: Colors.transparent,
    dividerColor: t.border,
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: {
        TargetPlatform.android: FadeForwardsPageTransitionsBuilder(),
      },
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: t.isDark ? const Color(0xFF22302A) : t.text,
      contentTextStyle: text.bodyMedium?.copyWith(color: t.isDark ? t.text : t.background),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Radii.md)),
      elevation: 0,
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: t.surface2,
      hintStyle: text.bodyMedium?.copyWith(color: t.textTertiary),
      contentPadding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg, vertical: Space.md + 2),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(Radii.md), borderSide: BorderSide(color: t.border)),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(Radii.md), borderSide: BorderSide(color: t.border)),
      focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(Radii.md), borderSide: BorderSide(color: t.brand, width: 1.4)),
    ),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: t.brand),
  );
}
