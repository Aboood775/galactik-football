import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/states.dart';
import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

/// Live progress of one analysis job (polls the server every 2 s).
class ProcessingScreen extends ConsumerStatefulWidget {
  const ProcessingScreen({super.key, required this.jobId});
  final String jobId;

  @override
  ConsumerState<ProcessingScreen> createState() => _ProcessingScreenState();
}

class _ProcessingScreenState extends ConsumerState<ProcessingScreen> {
  final _samples = <(DateTime, double)>[];

  /// Minutes left from the recent progress rate, null while unknown.
  int? _minutesLeft(double p) {
    final now = DateTime.now();
    if (_samples.isEmpty || _samples.last.$2 != p) _samples.add((now, p));
    while (_samples.length > 12) {
      _samples.removeAt(0);
    }
    if (_samples.length < 3) return null;
    final (t0, p0) = _samples.first;
    final dp = p - p0;
    final dt = now.difference(t0).inSeconds;
    if (dp <= 0 || dt <= 0) return null;
    return ((1 - p) / dp * dt / 60).ceil();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final job = ref.watch(jobProvider(widget.jobId));

    ref.listen(jobProvider(widget.jobId), (prev, next) {
      final j = next.value;
      if (j != null && j.status == JobStatus.done && prev?.value?.status != JobStatus.done) {
        ref.invalidate(jobsProvider);
      }
    });

    return DetailScaffold(
      header: PageHeader(
        title: l.processingTitle,
        subtitle: job.value == null ? null : matchTitle(l, job.value!),
        onBack: () => context.canPop() ? context.pop() : context.go('/'),
      ),
      body: job.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: ErrorState(error: e, onRetry: () => ref.invalidate(jobProvider(widget.jobId)))),
        data: (j) => j.status == JobStatus.failed ? _failed(context, l) : _progress(context, l, j),
      ),
      bottom: job.value?.status == JobStatus.done
          ? PrimaryButton(
              label: l.viewResults,
              icon: Icons.arrow_forward_rounded,
              onPressed: () => context.pushReplacement('/match/${widget.jobId}'),
            )
          : SecondaryButton(label: l.backHome, onPressed: () => context.go('/')),
    );
  }

  Widget _failed(BuildContext context, AppLocalizations l) => Center(
        child: SingleChildScrollView(
          child: EmptyState(
            icon: Icons.error_outline_rounded,
            title: l.failedTitle,
            body: l.failedBody,
            action: l.uploadFirst,
            onAction: () => context.pushReplacement('/upload'),
          ),
        ),
      );

  Widget _progress(BuildContext context, AppLocalizations l, Job j) {
    final t = context.tokens;
    final p = j.status == JobStatus.done ? 1.0 : j.progress;
    final left = j.status == JobStatus.running ? _minutesLeft(p) : null;
    final stageIndex = switch ((j.status, j.stage)) {
      (JobStatus.queued, _) => 1,
      (JobStatus.done, _) => 5,
      (_, 'detect') => 2,
      (_, 'draw') => 3,
      (_, 'finalize') => 4,
      _ => 2,
    };
    final steps = [l.stepUpload, l.stepQueue, l.stepDetect, l.stepDraw, l.stepFinalize];
    return ListView(
      padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.lg, Space.lg, Space.xl),
      children: [
        Center(child: _Ring(progress: p)),
        const SizedBox(height: Space.lg),
        Center(
          child: Text(
            j.status == JobStatus.done
                ? l.analysisReady
                : j.status == JobStatus.queued
                    ? l.statusQueued
                    : left == null
                        ? l.timeLeftUnknown
                        : (left <= 1 ? l.timeLeftSoon : l.timeLeft(n0(left))),
            style: context.text.titleMedium,
          ),
        ),
        const SizedBox(height: Space.xs),
        Center(child: Text(l.canLeave, textAlign: TextAlign.center, style: context.text.bodySmall)),
        const SizedBox(height: Space.xxl),
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(l.analyzingTitle, style: context.text.titleMedium),
              const SizedBox(height: Space.md),
              for (var i = 0; i < steps.length; i++)
                _Step(
                  label: steps[i],
                  state: i < stageIndex ? _S.done : (i == stageIndex ? _S.now : _S.later),
                  doneLabel: l.done,
                  last: i == steps.length - 1,
                  color: t.brand,
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _Ring extends StatelessWidget {
  const _Ring({required this.progress});
  final double progress;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: progress),
      duration: Motion.slow,
      curve: Motion.curve,
      builder: (context, v, _) => SizedBox.square(
        dimension: 200,
        child: CustomPaint(
          painter: _RingPainter(v, t),
          child: Center(
            child: Text.rich(
              TextSpan(children: [
                TextSpan(text: n0(v * 100), style: context.text.displaySmall),
                TextSpan(text: '%', style: context.text.titleLarge?.copyWith(color: t.textTertiary)),
              ]),
              textDirection: TextDirection.ltr,
            ),
          ),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  _RingPainter(this.p, this.t);
  final double p;
  final AppTokens t;

  @override
  void paint(Canvas canvas, Size s) {
    final c = s.center(Offset.zero);
    final r = s.width / 2 - 10;
    canvas.drawCircle(c, r, Paint()
      ..color = t.surface3
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12);
    final rect = Rect.fromCircle(center: c, radius: r);
    canvas.drawArc(
      rect,
      -math.pi / 2,
      2 * math.pi * p,
      false,
      Paint()
        ..shader = SweepGradient(
          startAngle: -math.pi / 2,
          endAngle: 3 * math.pi / 2,
          colors: [t.brand.withValues(alpha: 0.5), t.brand],
          transform: const GradientRotation(-math.pi / 2),
        ).createShader(rect)
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeWidth = 12,
    );
  }

  @override
  bool shouldRepaint(_RingPainter old) => old.p != p || old.t != t;
}

enum _S { done, now, later }

class _Step extends StatelessWidget {
  const _Step({required this.label, required this.state, required this.doneLabel, required this.last, required this.color});
  final String label;
  final _S state;
  final String doneLabel;
  final bool last;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final dot = switch (state) {
      _S.done => Container(
          width: 24,
          height: 24,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
          child: Icon(Icons.check_rounded, size: 16, color: t.onBrand),
        ),
      _S.now => SizedBox.square(dimension: 24, child: CircularProgressIndicator(strokeWidth: 2.4, color: color)),
      _S.later => Container(
          width: 24,
          height: 24,
          decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: t.borderStrong, width: 1.6)),
        ),
    };
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Column(children: [
            dot,
            if (!last) Expanded(child: Container(width: 2, color: state == _S.done ? color : t.border)),
          ]),
          const SizedBox(width: Space.md),
          Expanded(
            child: Padding(
              padding: EdgeInsetsDirectional.only(top: 2, bottom: last ? 0 : Space.lg),
              child: Row(children: [
                Expanded(
                  child: Text(label,
                      style: context.text.bodyLarge?.copyWith(
                        color: state == _S.later ? t.textTertiary : t.text,
                        fontWeight: state == _S.now ? FontWeight.w600 : FontWeight.w400,
                      )),
                ),
                if (state == _S.done) Text(doneLabel, style: context.text.labelSmall?.copyWith(color: color)),
              ]),
            ),
          ),
        ],
      ),
    );
  }
}
