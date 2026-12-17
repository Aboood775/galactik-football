import 'package:material_ui/material_ui.dart';

import '../theme/tokens.dart';
import 'pressable.dart';

/// The signature card: 20px corners, hairline border, brand-tinted two-layer shadow.
class AppCard extends StatelessWidget {
  const AppCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsetsDirectional.all(Space.lg),
    this.onTap,
    this.color,
    this.radius = Radii.lg,
    this.flat = false,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? color;
  final double radius;

  /// No shadow: for cards nested inside other cards.
  final bool flat;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final box = DecoratedBox(
      decoration: BoxDecoration(
        color: color ?? t.card,
        borderRadius: BorderRadius.circular(radius),
        border: Border.all(color: t.border),
        boxShadow: flat ? null : t.elevation,
      ),
      child: Padding(padding: padding, child: child),
    );
    if (onTap == null) return box;
    return Pressable(onTap: onTap!, child: box);
  }
}
