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

/// Brand mark: a rounded tile with pitch lines and a ball. Drawn in code, no asset.
class BrandMark extends StatelessWidget {
  const BrandMark({super.key, this.size = 40, this.progress = 1});
  final double size;

  /// 0..1 draws the lines in (splash animation).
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

  @override
  void paint(Canvas canvas, Size s) {
    final r = RRect.fromRectAndRadius(Offset.zero & s, Radius.circular(s.width * 0.28));
    canvas.drawRRect(
      r,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [t.brand, Color.lerp(t.brand, const Color(0xFF0B5E3E), 0.55)!],
        ).createShader(Offset.zero & s),
    );
    final line = Paint()
      ..color = Colors.white.withValues(alpha: 0.85)
      ..style = PaintingStyle.stroke
      ..strokeWidth = s.width * 0.05
      ..strokeCap = StrokeCap.round;
    final c = s.center(Offset.zero);
    canvas.drawArc(Rect.fromCircle(center: c, radius: s.width * 0.22), -1.5708, 6.2832 * p, false, line);
    canvas.drawLine(Offset(c.dx, s.height * 0.18), Offset(c.dx, s.height * (0.18 + 0.64 * p)), line);
    canvas.drawCircle(
      Offset(s.width * 0.72, s.height * 0.70),
      s.width * 0.09 * p,
      Paint()..color = t.accent,
    );
  }

  @override
  bool shouldRepaint(_MarkPainter old) => old.p != p || old.t != t;
}
