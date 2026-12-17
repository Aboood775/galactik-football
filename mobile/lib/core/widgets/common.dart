import 'package:material_ui/material_ui.dart';

import '../theme/tokens.dart';
import 'pressable.dart';

/// Section title with an optional quiet action on the other side.
class SectionHeader extends StatelessWidget {
  const SectionHeader({super.key, required this.title, this.action, this.onAction});

  final String title;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsetsDirectional.only(top: Space.xxl, bottom: Space.md),
      child: Row(
        children: [
          Expanded(child: Text(title, style: context.text.titleMedium)),
          if (action != null && onAction != null)
            Pressable(
              onTap: onAction!,
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: kTouchTarget, minWidth: kTouchTarget),
                child: Center(
                  child: Text(action!, style: context.text.labelMedium?.copyWith(color: context.tokens.brand)),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Selectable pill chip.
class AppChip extends StatelessWidget {
  const AppChip({super.key, required this.label, required this.selected, required this.onTap, this.dense = false});

  final String label;
  final bool selected;
  final VoidCallback onTap;
  final bool dense;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Pressable(
      onTap: onTap,
      child: AnimatedContainer(
        duration: Motion.fast,
        curve: Motion.curve,
        constraints: BoxConstraints(minHeight: dense ? 36 : kTouchTarget),
        padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg),
        alignment: Alignment.center,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(Radii.pill),
          color: selected ? t.text : t.surface2,
          border: Border.all(color: selected ? t.text : t.border),
        ),
        child: Text(
          label,
          style: context.text.labelMedium?.copyWith(color: selected ? t.background : t.textSecondary),
        ),
      ),
    );
  }
}

/// Small coloured status badge.
class StatusBadge extends StatelessWidget {
  const StatusBadge({super.key, required this.label, required this.color, this.background, this.icon});

  final String label;
  final Color color;
  final Color? background;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.sm + 2, vertical: Space.xs),
      decoration: BoxDecoration(
        color: background ?? color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(Radii.pill),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[Icon(icon, size: 13, color: color), const SizedBox(width: Space.xs)],
          Text(label, style: context.text.labelSmall?.copyWith(color: color, fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }
}

/// Icon inside a softly tinted rounded square.
class IconTile extends StatelessWidget {
  const IconTile({super.key, required this.icon, required this.color, this.size = 40});

  final IconData icon;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.13),
        borderRadius: BorderRadius.circular(Radii.sm + 2),
      ),
      child: Icon(icon, color: color, size: size * 0.5),
    );
  }
}

/// A number with its unit and a caption: the basic stat block.
class StatValue extends StatelessWidget {
  const StatValue({super.key, required this.value, required this.label, this.unit, this.big = false, this.color});

  final String value;
  final String label;
  final String? unit;
  final bool big;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final style = (big ? context.text.headlineMedium : context.text.titleLarge)?.copyWith(color: color ?? t.text);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text.rich(
          TextSpan(children: [
            TextSpan(text: value, style: style),
            if (unit != null)
              TextSpan(text: ' $unit', style: context.text.labelMedium?.copyWith(color: t.textTertiary)),
          ]),
        ),
        const SizedBox(height: 2),
        Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.bodySmall),
      ],
    );
  }
}

/// Stat block inside its own small card (2x2 grids, weekly tiles).
class StatTile extends StatelessWidget {
  const StatTile({super.key, required this.value, required this.label, this.unit, this.icon, this.color, this.badge});

  final String value;
  final String label;
  final String? unit;
  final IconData? icon;
  final Color? color;
  final String? badge;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: t.card,
        borderRadius: BorderRadius.circular(Radii.lg),
        border: Border.all(color: t.border),
        boxShadow: t.elevation,
      ),
      child: Padding(
        padding: const EdgeInsetsDirectional.all(Space.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (icon != null || badge != null)
              Row(children: [
                if (icon != null) IconTile(icon: icon!, color: color ?? t.brand, size: 34),
                const Spacer(),
                if (badge != null) StatusBadge(label: badge!, color: t.accent),
              ]),
            if (icon != null || badge != null) const SizedBox(height: Space.md),
            StatValue(value: value, unit: unit, label: label),
          ],
        ),
      ),
    );
  }
}

/// Two-tone possession bar with the team colours.
class PossessionBar extends StatelessWidget {
  const PossessionBar({super.key, required this.team0, this.height = 8});

  /// Team 0 share 0..100.
  final double team0;
  final double height;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final a = (team0.clamp(0, 100)) / 100;
    return ClipRRect(
      borderRadius: BorderRadius.circular(Radii.pill),
      child: SizedBox(
        height: height,
        child: TweenAnimationBuilder<double>(
          tween: Tween(begin: 0.5, end: a),
          duration: Motion.slow,
          curve: Motion.curve,
          builder: (context, v, _) => Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Expanded(flex: (v * 1000).round().clamp(1, 999), child: ColoredBox(color: t.team0)),
            const SizedBox(width: 3),
            Expanded(flex: ((1 - v) * 1000).round().clamp(1, 999), child: ColoredBox(color: t.team1)),
          ]),
        ),
      ),
    );
  }
}

/// One comparison row: value A, label, value B, and a split bar under it.
class CompareRow extends StatelessWidget {
  const CompareRow({super.key, required this.label, required this.a, required this.b, this.ratioA});

  final String label;
  final String a;
  final String b;

  /// 0..1 share of team 0, or null for no bar.
  final double? ratioA;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Padding(
      padding: const EdgeInsetsDirectional.symmetric(vertical: Space.sm + 2),
      child: Column(
        children: [
          Row(children: [
            Text(a, style: context.text.titleSmall?.copyWith(color: t.team0), textDirection: TextDirection.ltr),
            Expanded(child: Text(label, textAlign: TextAlign.center, style: context.text.bodySmall)),
            Text(b, style: context.text.titleSmall?.copyWith(color: t.team1), textDirection: TextDirection.ltr),
          ]),
          if (ratioA != null) ...[
            const SizedBox(height: Space.sm),
            PossessionBar(team0: ratioA! * 100, height: 5),
          ],
        ],
      ),
    );
  }
}

/// Team name with its colour dot.
class TeamLabel extends StatelessWidget {
  const TeamLabel({super.key, required this.name, required this.team, this.end = false});

  final String name;
  final int team;
  final bool end;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final dot = Container(width: 8, height: 8, decoration: BoxDecoration(color: t.team(team), shape: BoxShape.circle));
    final label = Flexible(
      child: Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.labelMedium),
    );
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: end ? [label, const SizedBox(width: Space.sm - 2), dot] : [dot, const SizedBox(width: Space.sm - 2), label],
    );
  }
}

/// Floating, rounded snackbar that hides by itself.
void showAppSnack(BuildContext context, String message, {bool error = false}) {
  final t = context.tokens;
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      content: Row(children: [
        Icon(error ? Icons.error_outline_rounded : Icons.check_circle_rounded, size: 20, color: error ? t.error : t.brand),
        const SizedBox(width: Space.md),
        Expanded(child: Text(message)),
      ]),
      duration: const Duration(seconds: 3),
      margin: const EdgeInsetsDirectional.fromSTEB(Space.lg, 0, Space.lg, 104),
    ));
}
