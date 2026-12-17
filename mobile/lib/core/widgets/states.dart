import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../data/api_client.dart';
import '../../l10n/gen/app_localizations.dart';
import '../theme/tokens.dart';
import 'buttons.dart';

/// Shimmering placeholder in the shape of the content that is loading.
class Skeleton extends StatefulWidget {
  const Skeleton({super.key, this.width, required this.height, this.radius = Radii.sm});

  final double? width;
  final double height;
  final double radius;

  @override
  State<Skeleton> createState() => _SkeletonState();
}

class _SkeletonState extends State<Skeleton> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1300))
    ..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return AnimatedBuilder(
      animation: _c,
      builder: (context, _) {
        final x = _c.value * 3 - 1;
        return Container(
          width: widget.width,
          height: widget.height,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(widget.radius),
            gradient: LinearGradient(
              begin: Alignment(x - 1, 0),
              end: Alignment(x + 1, 0),
              colors: [t.surface2, t.surface3, t.surface2],
            ),
          ),
        );
      },
    );
  }
}

/// Skeleton of a card: title line, big number row, a few lines.
class CardSkeleton extends StatelessWidget {
  const CardSkeleton({super.key, this.height = 180});
  final double height;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Container(
      height: height,
      padding: const EdgeInsetsDirectional.all(Space.lg),
      decoration: BoxDecoration(
        color: t.card,
        borderRadius: BorderRadius.circular(Radii.lg),
        border: Border.all(color: t.border),
      ),
      child: const Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Skeleton(width: 120, height: 12),
          SizedBox(height: Space.md),
          Skeleton(width: 200, height: 22),
          Spacer(),
          Skeleton(height: 8, radius: Radii.pill),
          SizedBox(height: Space.lg),
          Row(children: [
            Expanded(child: Skeleton(height: 34)),
            SizedBox(width: Space.md),
            Expanded(child: Skeleton(height: 34)),
            SizedBox(width: Space.md),
            Expanded(child: Skeleton(height: 34)),
          ]),
        ],
      ),
    );
  }
}

/// Small pitch with a dashed ball path, drawn in brand colours (empty states).
class _EmptyPitchPainter extends CustomPainter {
  _EmptyPitchPainter(this.t);
  final AppTokens t;

  @override
  void paint(Canvas canvas, Size s) {
    final r = RRect.fromRectAndRadius(Offset.zero & s, const Radius.circular(18));
    canvas.drawRRect(r, Paint()..color = t.brandSoft);
    final line = Paint()
      ..color = t.brand.withValues(alpha: 0.45)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6;
    canvas.drawRRect(r.deflate(10), line);
    canvas.drawLine(Offset(s.width / 2, 10), Offset(s.width / 2, s.height - 10), line);
    canvas.drawCircle(s.center(Offset.zero), s.height * 0.18, line);
    final path = Path()
      ..moveTo(s.width * 0.18, s.height * 0.72)
      ..quadraticBezierTo(s.width * 0.42, s.height * 0.12, s.width * 0.78, s.height * 0.38);
    final dash = Paint()
      ..color = t.accent
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.2
      ..strokeCap = StrokeCap.round;
    for (final m in path.computeMetrics()) {
      for (double d = 0; d < m.length; d += 10) {
        canvas.drawPath(m.extractPath(d, math.min(d + 5, m.length)), dash);
      }
    }
    canvas.drawCircle(Offset(s.width * 0.18, s.height * 0.72), 5, Paint()..color = t.team0);
    canvas.drawCircle(Offset(s.width * 0.78, s.height * 0.38), 5, Paint()..color = t.team0);
    canvas.drawCircle(Offset(s.width * 0.6, s.height * 0.62), 5, Paint()..color = t.team1);
  }

  @override
  bool shouldRepaint(_EmptyPitchPainter old) => old.t != t;
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.title, required this.body, this.action, this.onAction, this.icon});

  final String title;
  final String body;
  final String? action;
  final VoidCallback? onAction;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Padding(
      padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.xxl, vertical: Space.xxxl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon == null)
            CustomPaint(size: const Size(168, 104), painter: _EmptyPitchPainter(t))
          else
            Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(color: t.brandSoft, shape: BoxShape.circle),
              child: Icon(icon, color: t.brand, size: 32),
            ),
          const SizedBox(height: Space.xl),
          Text(title, textAlign: TextAlign.center, style: context.text.titleLarge),
          const SizedBox(height: Space.sm),
          Text(body, textAlign: TextAlign.center, style: context.text.bodyMedium),
          if (action != null && onAction != null) ...[
            const SizedBox(height: Space.xl),
            SizedBox(width: 220, child: PrimaryButton(label: action!, onPressed: onAction, icon: Icons.add_rounded)),
          ],
        ],
      ),
    );
  }
}

/// Friendly error in the user's language with a retry button. Never shows exception text.
class ErrorState extends StatelessWidget {
  const ErrorState({super.key, required this.error, required this.onRetry, this.compact = false});

  final Object error;
  final VoidCallback onRetry;
  final bool compact;

  static String message(AppLocalizations l, Object error) {
    if (error is ApiException) {
      return switch (error.kind) {
        ApiErrorKind.network => l.errorNetwork,
        ApiErrorKind.tooBig => l.errorTooBig,
        ApiErrorKind.badVideo => l.errorBadVideo,
        ApiErrorKind.notReady => l.reportPending,
        ApiErrorKind.unauthorized => l.authExpired,
        _ => l.errorServer,
      };
    }
    return l.errorServer;
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final offline = error is ApiException && (error as ApiException).kind == ApiErrorKind.network;
    return Padding(
      padding: EdgeInsetsDirectional.symmetric(horizontal: Space.xxl, vertical: compact ? Space.lg : Space.xxxl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 64,
            height: 64,
            decoration: BoxDecoration(color: t.errorSoft, shape: BoxShape.circle),
            child: Icon(offline ? Icons.wifi_off_rounded : Icons.error_outline_rounded, color: t.error, size: 28),
          ),
          const SizedBox(height: Space.lg),
          Text(l.errorTitle, textAlign: TextAlign.center, style: context.text.titleMedium),
          const SizedBox(height: Space.sm),
          Text(message(l, error), textAlign: TextAlign.center, style: context.text.bodyMedium),
          const SizedBox(height: Space.lg),
          SecondaryButton(label: l.retry, onPressed: onRetry, icon: Icons.refresh_rounded),
        ],
      ),
    );
  }
}
