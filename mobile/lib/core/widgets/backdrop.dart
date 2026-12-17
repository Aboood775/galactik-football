import 'package:material_ui/material_ui.dart';

import '../theme/tokens.dart';

/// Screen background with life: a soft brand glow at the top and faint pitch lines
/// (centre circle, halfway line, box) — the app's recurring motif.
class Backdrop extends StatelessWidget {
  const Backdrop({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return DecoratedBox(
      decoration: BoxDecoration(color: t.background),
      child: Stack(
        children: [
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: const AlignmentDirectional(0.9, -1.1).resolve(Directionality.of(context)),
                  radius: 1.1,
                  colors: [t.backgroundGlow, t.background.withValues(alpha: 0)],
                ),
              ),
            ),
          ),
          Positioned.fill(child: CustomPaint(painter: PitchLinesPainter(t.pitchLine))),
          child,
        ],
      ),
    );
  }
}

class PitchLinesPainter extends CustomPainter {
  PitchLinesPainter(this.color);
  final Color color;

  @override
  void paint(Canvas canvas, Size s) {
    final p = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2;
    final cx = s.width / 2;
    final top = s.height * 0.10;
    canvas.drawCircle(Offset(cx, top), s.width * 0.28, p);
    canvas.drawLine(Offset(0, top), Offset(s.width, top), p);
    final box = Rect.fromCenter(center: Offset(cx, s.height), width: s.width * 0.66, height: s.height * 0.36);
    canvas.drawRect(box, p);
    final small = Rect.fromCenter(center: Offset(cx, s.height), width: s.width * 0.32, height: s.height * 0.14);
    canvas.drawRect(small, p);
  }

  @override
  bool shouldRepaint(PitchLinesPainter old) => old.color != color;
}

/// Brand mark, same drawing as the launcher icon: a green comet trail ending in a ball,
/// on a dark rounded tile. Drawn in code, no asset.
class BrandMark extends StatelessWidget {
  const BrandMark({super.key, this.size = 40, this.progress = 1});
  final double size;

  /// 0..1 grows the trail towards the ball (splash animation).
  final double progress;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return SizedBox.square(dimension: size, child: CustomPaint(painter: _MarkPainter(t, progress)));
  }
}

class _MarkPainter extends CustomPainter {
  _MarkPainter(this.t, this.p);
  final AppTokens t;
  final double p;

  static const _tile = Color(0xFF0D1311);
  static const _ball = Color(0xFFF2EFE6);
  static const _green = Color(0xFF16C784); // same as the launcher icon in both themes

  @override
  void paint(Canvas canvas, Size s) {
    final w = s.width;
    final r = RRect.fromRectAndRadius(Offset.zero & s, Radius.circular(w * 0.26));
    canvas.drawRRect(r, Paint()..color = _tile);
    if (!t.isDark) {
      canvas.drawRRect(r, Paint()
        ..color = t.borderStrong
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1);
    }
    canvas.save();
    canvas.clipRRect(r);
    // comet: two quadratic edges from the tail (bottom-left) to the ball, wide near the ball
    final tail = Offset(w * 0.17, w * 0.78);
    final ball = Offset(w * 0.68, w * 0.35);
    final head = Offset.lerp(tail, ball, p)!;
    final trail = Path()
      ..moveTo(tail.dx, tail.dy)
      ..quadraticBezierTo(w * 0.26 * (1 + (1 - p)), w * 0.40 + w * 0.2 * (1 - p), head.dx - w * 0.06, head.dy - w * 0.08)
      ..lineTo(head.dx - w * 0.02, head.dy + w * 0.10)
      ..quadraticBezierTo(w * 0.34 + w * 0.1 * (1 - p), w * 0.50 + w * 0.15 * (1 - p), tail.dx + w * 0.02, tail.dy + w * 0.01)
      ..close();
    canvas.drawPath(trail, Paint()..color = _green);
    final br = w * 0.095 * p.clamp(0.0, 1.0);
    canvas.drawCircle(head, br + w * 0.012, Paint()..color = _tile);
    canvas.drawCircle(head, br, Paint()..color = _ball);
    canvas.restore();
  }

  @override
  bool shouldRepaint(_MarkPainter old) => old.p != p || old.t != t;
}
