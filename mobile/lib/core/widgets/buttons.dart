import 'package:material_ui/material_ui.dart';

import '../theme/tokens.dart';
import 'pressable.dart';

/// The one main action of a screen: brand pill with a soft brand glow under it.
class PrimaryButton extends StatelessWidget {
  const PrimaryButton({super.key, required this.label, this.onPressed, this.icon, this.loading = false, this.progress});

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;

  /// When set (0..1) the pill fills from the start edge, e.g. upload progress.
  final double? progress;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final enabled = onPressed != null && !loading;
    final content = Row(
      mainAxisSize: MainAxisSize.min,
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        if (loading && progress == null)
          SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2, color: t.onBrand))
        else if (icon != null)
          Icon(icon, size: 20, color: t.onBrand),
        if (loading || icon != null) const SizedBox(width: Space.sm),
        Flexible(
          child: Text(label,
              overflow: TextOverflow.ellipsis,
              style: context.text.labelLarge?.copyWith(color: t.onBrand)),
        ),
      ],
    );
    final pill = AnimatedOpacity(
      opacity: enabled || loading ? 1 : 0.45,
      duration: Motion.fast,
      child: Container(
        height: 56,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(Radii.pill),
          color: progress == null ? t.brand : t.brand.withValues(alpha: 0.55),
          boxShadow: [
            BoxShadow(color: t.brand.withValues(alpha: t.isDark ? 0.30 : 0.25), blurRadius: 22, offset: const Offset(0, 8)),
          ],
        ),
        clipBehavior: Clip.antiAlias,
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (progress != null)
              AnimatedFractionallySizedBox(
                duration: Motion.fast,
                curve: Motion.curve,
                alignment: AlignmentDirectional.centerStart,
                widthFactor: progress!.clamp(0.0, 1.0),
                child: ColoredBox(color: t.brand),
              ),
            Padding(padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.xl), child: content),
          ],
        ),
      ),
    );
    if (!enabled) return pill;
    return Pressable(onTap: onPressed!, child: pill);
  }
}

/// Quiet pill with a hairline border.
class SecondaryButton extends StatelessWidget {
  const SecondaryButton({super.key, required this.label, required this.onPressed, this.icon, this.height = 48});

  final String label;
  final VoidCallback onPressed;
  final IconData? icon;
  final double height;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Pressable(
      onTap: onPressed,
      child: Container(
        height: height,
        padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.xl),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(Radii.pill),
          color: t.surface2,
          border: Border.all(color: t.borderStrong),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (icon != null) ...[Icon(icon, size: 18, color: t.text), const SizedBox(width: Space.sm)],
            Flexible(child: Text(label, overflow: TextOverflow.ellipsis, style: context.text.labelLarge)),
          ],
        ),
      ),
    );
  }
}

/// Round 44px icon button on a soft surface.
class AppIconButton extends StatelessWidget {
  const AppIconButton({super.key, required this.icon, required this.onPressed, required this.tooltip});

  final IconData icon;
  final VoidCallback onPressed;
  final String tooltip;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Tooltip(
      message: tooltip,
      child: Pressable(
        onTap: onPressed,
        scale: 0.92,
        semanticLabel: tooltip,
        child: Container(
          width: kTouchTarget,
          height: kTouchTarget,
          decoration: BoxDecoration(shape: BoxShape.circle, color: t.surface2, border: Border.all(color: t.border)),
          child: Icon(icon, size: 20, color: t.text),
        ),
      ),
    );
  }
}

/// Back button that points the right way in RTL and LTR.
class AppBackButton extends StatelessWidget {
  const AppBackButton({super.key, required this.onPressed});
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => AppIconButton(
        icon: Icons.arrow_back_rounded,
        onPressed: onPressed,
        tooltip: MaterialLocalizations.of(context).backButtonTooltip,
      );
}
