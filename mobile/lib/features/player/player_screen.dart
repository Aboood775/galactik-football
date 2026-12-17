import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/states.dart';
import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

class PlayerScreen extends ConsumerWidget {
  const PlayerScreen({super.key, required this.jobId, required this.playerId});
  final String jobId;
  final int playerId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final job = ref.watch(jobProvider(jobId));
    final stats = ref.watch(statsProvider(jobId));
    return DetailScaffold(
      header: PageHeader(title: l.playerCard, onBack: () => context.canPop() ? context.pop() : context.go('/')),
      body: switch ((job, stats)) {
        (AsyncError(:final error), _) || (_, AsyncError(:final error)) => Center(
            child: ErrorState(error: error, onRetry: () => ref.invalidate(statsProvider(jobId))),
          ),
        (AsyncData(value: final j), AsyncData(value: final s)) => s.player(playerId) == null
            ? Center(child: EmptyState(icon: Icons.person_off_outlined, title: l.noPlayers, body: ''))
            : _Card(job: j, stats: s, p: s.player(playerId)!),
        _ => ListView(
            padding: const EdgeInsetsDirectional.all(Space.lg),
            children: const [
              CardSkeleton(height: 150),
              SizedBox(height: Space.lg),
              Skeleton(height: 220, radius: Radii.lg),
            ],
          ),
      },
    );
  }
}

class _Card extends ConsumerWidget {
  const _Card({required this.job, required this.stats, required this.p});
  final Job job;
  final MatchStats stats;
  final PlayerStat p;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final color = t.team(p.team);
    final isTopRunner = stats.topRunner?.id == p.id;
    final heat = 'heatmaps/player_${p.id}.png';
    final repo = ref.read(repositoryProvider);
    return ListView(
      padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.xxxl),
      children: [
        AppCard(
          padding: const EdgeInsetsDirectional.all(Space.xl),
          child: Row(children: [
            Container(
              width: 72,
              height: 72,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(colors: [color, color.withValues(alpha: 0.6)]),
                boxShadow: [BoxShadow(color: color.withValues(alpha: 0.35), blurRadius: 18, offset: const Offset(0, 6))],
              ),
              child: Text('${p.id}', style: context.text.headlineMedium?.copyWith(color: Colors.white)),
            ),
            const SizedBox(width: Space.lg),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(l.playerNumber('${p.id}'), style: context.text.headlineSmall),
                const SizedBox(height: 2),
                Text('${teamName(l, job, p.team)}${p.isGoalkeeper ? ' · ${l.goalkeeper}' : ''}', style: context.text.bodyMedium),
                Text(l.visibleFor(n0(p.visibleS)), style: context.text.bodySmall),
                if (isTopRunner) ...[
                  const SizedBox(height: Space.sm),
                  StatusBadge(label: l.topRunner, color: t.accent, icon: Icons.emoji_events_rounded),
                ],
              ]),
            ),
          ]),
        ),
        const SizedBox(height: Space.md),
        Row(children: [
          Expanded(child: StatTile(value: distance(l, p.distanceM).$1, unit: distance(l, p.distanceM).$2, label: l.distance, icon: Icons.route_rounded, color: t.team0)),
          const SizedBox(width: Space.md),
          Expanded(child: StatTile(value: n1(p.topSpeed), unit: l.kmh, label: l.topSpeed, icon: Icons.speed_rounded, color: t.accent)),
        ]),
        const SizedBox(height: Space.md),
        Row(children: [
          Expanded(child: StatTile(value: n0(p.sprints), label: l.sprints, icon: Icons.bolt_rounded, color: t.brand)),
          const SizedBox(width: Space.md),
          Expanded(
            child: StatTile(
              value: n0(p.passesCompleted),
              unit: p.passesAttempted == null ? null : l.passesOf(n0(p.passesAttempted)),
              label: l.passesCompleted,
              icon: Icons.swap_horiz_rounded,
              color: t.team1,
            ),
          ),
        ]),
        SectionHeader(title: l.heatmap),
        AppCard(
          padding: const EdgeInsetsDirectional.all(Space.sm),
          child: job.has(heat)
              ? ClipRRect(
                  borderRadius: BorderRadius.circular(Radii.md),
                  child: Image.network(
                    repo.fileUrl(job.id, heat),
                    headers: repo.mediaHeaders,
                    fit: BoxFit.contain,
                    loadingBuilder: (c, child, progress) =>
                        progress == null ? child : const AspectRatio(aspectRatio: 1.4, child: Skeleton(height: double.infinity)),
                    errorBuilder: (c, e, s) => Padding(
                      padding: const EdgeInsetsDirectional.all(Space.xl),
                      child: Text(l.videoUnavailable, textAlign: TextAlign.center, style: context.text.bodySmall),
                    ),
                  ),
                )
              : Padding(
                  padding: const EdgeInsetsDirectional.all(Space.xl),
                  child: Text(l.noHeatmap, textAlign: TextAlign.center, style: context.text.bodyMedium),
                ),
        ),
        if (p.speedCurve.whereType<double>().length >= 2) ...[
          SectionHeader(title: l.speedOverMatch),
          AppCard(child: _SpeedChart(curve: p.speedCurve, avg: p.avgSpeed, color: t.brand)),
        ],
        const SizedBox(height: Space.lg),
        Row(children: [
          Icon(Icons.info_outline_rounded, size: 16, color: t.textTertiary),
          const SizedBox(width: Space.sm),
          Expanded(child: Text(l.trackIdNote, style: context.text.bodySmall)),
        ]),
      ],
    );
  }
}

class _SpeedChart extends StatelessWidget {
  const _SpeedChart({required this.curve, required this.avg, required this.color});
  final List<double?> curve;
  final double? avg;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    var peakI = 0;
    var peak = 0.0;
    for (var i = 0; i < curve.length; i++) {
      final v = curve[i];
      if (v != null && v > peak) (peak, peakI) = (v, i);
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(children: [
          Expanded(child: Text(l.averageSpeed(n1(avg)), style: context.text.bodySmall)),
          StatusBadge(label: '${n1(peak)} ${l.kmh} · ${clock(peakI.toDouble())}', color: t.accent),
        ]),
        const SizedBox(height: Space.md),
        SizedBox(
          height: 120,
          width: double.infinity,
          // time runs left to right in both languages, like the video
          child: Directionality(
            textDirection: TextDirection.ltr,
            child: CustomPaint(painter: _ChartPainter(curve, color, t.border, t.accent, peakI)),
          ),
        ),
        const SizedBox(height: Space.xs),
        Directionality(
          textDirection: TextDirection.ltr,
          child: Row(children: [
            Text(l.start, style: context.text.labelSmall),
            const Spacer(),
            Text(l.end, style: context.text.labelSmall),
          ]),
        ),
      ],
    );
  }
}

class _ChartPainter extends CustomPainter {
  _ChartPainter(this.v, this.color, this.grid, this.peakColor, this.peakI);
  final List<double?> v;
  final Color color;
  final Color grid;
  final Color peakColor;
  final int peakI;

  @override
  void paint(Canvas canvas, Size s) {
    final maxV = v.whereType<double>().fold<double>(1, (a, b) => b > a ? b : a) * 1.15;
    final g = Paint()
      ..color = grid
      ..strokeWidth = 1;
    for (var i = 1; i <= 3; i++) {
      canvas.drawLine(Offset(0, s.height * i / 4), Offset(s.width, s.height * i / 4), g);
    }
    Offset pt(int i, double y) => Offset(v.length == 1 ? 0 : s.width * i / (v.length - 1), s.height - s.height * y / maxV);
    final line = Path();
    final fill = Path();
    var open = false;
    double? lastX;
    for (var i = 0; i < v.length; i++) {
      final y = v[i];
      if (y == null) {
        if (open) {
          fill
            ..lineTo(lastX!, s.height)
            ..close();
        }
        open = false;
        continue;
      }
      final p = pt(i, y);
      if (!open) {
        line.moveTo(p.dx, p.dy);
        fill
          ..moveTo(p.dx, s.height)
          ..lineTo(p.dx, p.dy);
        open = true;
      } else {
        line.lineTo(p.dx, p.dy);
        fill.lineTo(p.dx, p.dy);
      }
      lastX = p.dx;
    }
    if (open) {
      fill
        ..lineTo(lastX!, s.height)
        ..close();
    }
    canvas.drawPath(
      fill,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [color.withValues(alpha: 0.28), color.withValues(alpha: 0)],
        ).createShader(Offset.zero & s),
    );
    canvas.drawPath(
      line,
      Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.4
        ..strokeJoin = StrokeJoin.round,
    );
    final pv = v[peakI];
    if (pv != null) {
      final p = pt(peakI, pv);
      canvas.drawCircle(p, 6, Paint()..color = peakColor.withValues(alpha: 0.25));
      canvas.drawCircle(p, 3.5, Paint()..color = peakColor);
    }
  }

  @override
  bool shouldRepaint(_ChartPainter old) => old.v != v || old.color != color;
}
