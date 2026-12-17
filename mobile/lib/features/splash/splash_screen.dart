import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/tokens.dart';
import '../../core/widgets/backdrop.dart';
import '../../l10n/gen/app_localizations.dart';

/// Short logo animation (~2 s); the native splash uses the same background colour.
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void initState() {
    super.initState();
    _c.forward().then((_) => Future<void>.delayed(const Duration(milliseconds: 500))).then((_) {
      if (mounted) context.go('/');
    });
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Scaffold(
      body: Backdrop(
        child: Center(
          child: AnimatedBuilder(
            animation: _c,
            builder: (context, _) {
              final v = Curves.easeOutCubic.transform(_c.value);
              final text = Curves.easeOut.transform(((_c.value - 0.45) / 0.55).clamp(0.0, 1.0));
              return Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Transform.scale(scale: 0.8 + 0.2 * v, child: BrandMark(size: 88, progress: v)),
                  const SizedBox(height: Space.xl),
                  Opacity(
                    opacity: text,
                    child: Transform.translate(
                      offset: Offset(0, 8 * (1 - text)),
                      child: Text(l.appTitle, style: context.text.headlineSmall),
                    ),
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}
