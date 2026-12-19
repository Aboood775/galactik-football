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
import 'match_video.dart';

enum _View { map, video }

enum _Tab { summary, players }

class ResultsScreen extends ConsumerStatefulWidget {
  const ResultsScreen({super.key, required this.jobId});
  final String jobId;

  @override
  ConsumerState<ResultsScreen> createState() => _ResultsScreenState();
}

class _ResultsScreenState extends ConsumerState<ResultsScreen> {
  _View _view = _View.video;
  _Tab _tab = _Tab.summary;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final job = ref.watch(jobProvider(widget.jobId));
    final stats = ref.watch(statsProvider(widget.jobId));
    final locale = Localizations.localeOf(context).languageCode;
    final j = job.value;

    return DetailScaffold(
      header: PageHeader(
        title: j == null ? l.resultsTitle : matchTitle(l, j),
        subtitle: j == null
            ? null
            : '${pitchLabel(l, j.pitch)} · ${shortDate(locale, j.createdAt)}'
                '${stats.value == null ? '' : ' · ${l.analyzedSeconds(n0(stats.value!.durationS))}'}',
        onBack: () => context.canPop() ? context.pop() : context.go('/'),
      ),
      body: switch ((job, stats)) {
        (AsyncError(:final error), _) || (_, AsyncError(:final error)) => Center(
            child: ErrorState(
              error: error,
              onRetry: () {
                ref.invalidate(jobProvider(widget.jobId));
                ref.invalidate(statsProvider(widget.jobId));
              },
            ),
          ),
        (AsyncData(value: final j), AsyncData(value: final s)) => _content(context, l, j, s),
        _ => ListView(
            padding: const EdgeInsetsDirectional.all(Space.lg),
            children: const [
              Skeleton(height: 210, radius: Radii.lg),
              SizedBox(height: Space.lg),
              Skeleton(height: 44, radius: Radii.pill),
              SizedBox(height: Space.lg),
              CardSkeleton(height: 300),
            ],
          ),
      },
    );
  }

  Widget _content(BuildContext context, AppLocalizations l, Job j, MatchStats s) {
    final repo = ref.read(repositoryProvider);
    String? url(String f) => j.has(f) ? repo.fileUrl(j, f) : null;
    final videoUrl = _view == _View.video ? (url('annotated_web.mp4') ?? url('annotated.mp4')) : (url('tactical_web.mp4') ?? url('tactical.mp4'));
    return ListView(
      padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.xxxl),
      children: [
        AppCard(
          padding: const EdgeInsetsDirectional.all(Space.sm),
          child: Column(children: [
            MatchVideo(key: ValueKey(videoUrl), url: videoUrl, headers: repo.mediaHeaders, aspect: _view == _View.map ? 1.5 : 16 / 9),
            const SizedBox(height: Space.sm),
            Row(children: [
              Expanded(child: AppChip(dense: true, label: l.tabVideo, selected: _view == _View.video, onTap: () => setState(() => _view = _View.video))),
              const SizedBox(width: Space.sm),
              Expanded(child: AppChip(dense: true, label: l.tabMap, selected: _view == _View.map, onTap: () => setState(() => _view = _View.map))),
            ]),
          ]),
        ),
        const SizedBox(height: Space.lg),
        _Tabs(
          tab: _tab,
          onTab: (t) => setState(() => _tab = t),
          onReport: () => context.push('/match/${j.id}/report'),
        ),
        const SizedBox(height: Space.lg),
        AnimatedSwitcher(
          duration: Motion.normal,
          switchInCurve: Motion.curve,
          child: _tab == _Tab.summary
              ? _Summary(key: const ValueKey('s'), job: j, stats: s)
              : _Players(key: const ValueKey('p'), job: j, stats: s),
        ),
      ],
    );
  }
}

class _Tabs extends StatelessWidget {
  const _Tabs({required this.tab, required this.onTab, required this.onReport});
  final _Tab tab;
  final ValueChanged<_Tab> onTab;
  final VoidCallback onReport;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Row(children: [
      Expanded(child: AppChip(label: l.tabSummary, selected: tab == _Tab.summary, onTap: () => onTab(_Tab.summary))),
      const SizedBox(width: Space.sm),
      Expanded(child: AppChip(label: l.tabPlayers, selected: tab == _Tab.players, onTap: () => onTab(_Tab.players))),
      const SizedBox(width: Space.sm),
      Expanded(child: AppChip(label: l.tabReport, selected: false, onTap: onReport)),
    ]);
  }
}

double? _ratio(num? a, num? b) {
  if (a == null || b == null || a + b <= 0) return null;
  return a / (a + b);
}

class _Summary extends StatelessWidget {
  const _Summary({super.key, required this.job, required this.stats});
  final Job job;
  final MatchStats stats;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final a = stats.teams[0], b = stats.teams[1];
    String passes(TeamStats x) => '${n0(x.passes.completed)} / ${n0(x.passes.attempted)}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        AppCard(
          padding: const EdgeInsetsDirectional.all(Space.xl),
          child: Column(children: [
            Row(children: [
              Expanded(child: TeamLabel(name: teamName(l, job, 0), team: 0)),
              Expanded(child: Align(alignment: AlignmentDirectional.centerEnd, child: TeamLabel(name: teamName(l, job, 1), team: 1, end: true))),
            ]),
            const SizedBox(height: Space.lg),
            Row(children: [
              Text(pct(a.possession), style: context.text.headlineMedium?.copyWith(color: t.team0)),
              Expanded(child: Text(l.possession, textAlign: TextAlign.center, style: context.text.bodySmall)),
              Text(pct(b.possession), style: context.text.headlineMedium?.copyWith(color: t.team1)),
            ]),
            const SizedBox(height: Space.sm),
            PossessionBar(team0: a.possession ?? 50, height: 10),
            const SizedBox(height: Space.lg),
            Divider(height: 1, color: t.border),
            const SizedBox(height: Space.sm),
            CompareRow(label: l.passesCompleted, a: passes(a), b: passes(b), ratioA: _ratio(a.passes.completed, b.passes.completed)),
            CompareRow(label: l.distanceKm, a: km(a.distanceM), b: km(b.distanceM), ratioA: _ratio(a.distanceM, b.distanceM)),
            CompareRow(label: l.sprints, a: n0(a.sprints), b: n0(b.sprints), ratioA: _ratio(a.sprints, b.sprints)),
            if (a.spaceControl != null)
              CompareRow(label: l.spaceControl, a: pct(a.spaceControl), b: pct(b.spaceControl), ratioA: _ratio(a.spaceControl, b.spaceControl)),
          ]),
        ),
        if (a.formation != null || b.formation != null) ...[
          const SizedBox(height: Space.lg),
          _Formations(job: job, a: a, b: b),
        ],
        const SizedBox(height: Space.lg),
        _ReportTeaser(job: job),
      ],
    );
  }
}

/// Each team's shape from average positions: label, its lines as dots (attack upward), width / depth.
class _Formations extends StatelessWidget {
  const _Formations({required this.job, required this.a, required this.b});
  final Job job;
  final TeamStats a;
  final TeamStats b;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    Widget team(int i, TeamStats s) {
      final color = i == 0 ? t.team0 : t.team1;
      final lines = (s.formation ?? '').split('-').map(int.tryParse).whereType<int>().toList();
      return Expanded(
        child: Column(children: [
          TeamLabel(name: teamName(l, job, i), team: i),
          const SizedBox(height: Space.sm),
          Text(s.formation ?? '–', style: context.text.headlineSmall?.copyWith(color: color), textDirection: TextDirection.ltr),
          const SizedBox(height: Space.md),
          for (final n in lines.reversed)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 5),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                children: [for (var k = 0; k < n; k++) Container(width: 12, height: 12, decoration: BoxDecoration(color: color, shape: BoxShape.circle))],
              ),
            ),
          const SizedBox(height: Space.md),
          Text(l.teamShape(n0(s.widthM), n0(s.depthM)), style: context.text.bodySmall, textAlign: TextAlign.center),
        ]),
      );
    }

    return AppCard(
      padding: const EdgeInsetsDirectional.all(Space.xl),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(l.formation, style: context.text.titleMedium),
        Text(l.formationHint, style: context.text.bodySmall),
        const SizedBox(height: Space.lg),
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [team(0, a), const SizedBox(width: Space.lg), team(1, b)]),
      ]),
    );
  }
}

class _ReportTeaser extends ConsumerWidget {
  const _ReportTeaser({required this.job});
  final Job job;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final lang = Localizations.localeOf(context).languageCode == 'ar' ? 'ar' : 'en';
    final report = ref.watch(reportProvider((id: job.id, lang: lang)));
    final firstParagraph = report.value
        ?.split('\n')
        .map((s) => s.trim())
        .firstWhere((s) => s.isNotEmpty && !s.startsWith('#') && !s.startsWith('|'), orElse: () => '');
    return AppCard(
      onTap: () => context.push('/match/${job.id}/report'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [
            IconTile(icon: Icons.article_rounded, color: t.accent, size: 36),
            const SizedBox(width: Space.md),
            Expanded(child: Text(l.matchReport, style: context.text.titleMedium)),
          ]),
          const SizedBox(height: Space.md),
          if (report.isLoading) ...[
            const Skeleton(height: 12),
            const SizedBox(height: Space.sm),
            const Skeleton(height: 12, width: 220),
          ] else
            Text(
              (firstParagraph ?? '').replaceAll('**', '').isEmpty ? l.reportPending : firstParagraph!.replaceAll('**', ''),
              maxLines: 3,
              overflow: TextOverflow.ellipsis,
              style: context.text.bodyMedium,
            ),
          const SizedBox(height: Space.md),
          Text(l.readFullReport, style: context.text.labelMedium?.copyWith(color: t.brand)),
        ],
      ),
    );
  }
}

class _Players extends StatelessWidget {
  const _Players({super.key, required this.job, required this.stats});
  final Job job;
  final MatchStats stats;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final players = stats.mainPlayers;
    if (players.isEmpty) {
      return AppCard(child: EmptyState(icon: Icons.groups_rounded, title: l.noPlayers, body: l.uploadTip));
    }
    return Column(
      children: [
        for (final p in players) ...[
          AppCard(
            padding: const EdgeInsetsDirectional.all(Space.md),
            onTap: () => context.push('/match/${job.id}/player/${p.id}'),
            child: Row(children: [
              Container(
                width: 44,
                height: 44,
                alignment: Alignment.center,
                decoration: BoxDecoration(color: t.team(p.team).withValues(alpha: 0.15), shape: BoxShape.circle),
                child: Text('${p.id}', style: context.text.titleSmall?.copyWith(color: t.team(p.team))),
              ),
              const SizedBox(width: Space.md),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(p.isGoalkeeper ? '${l.playerNumber('${p.id}')} · ${l.goalkeeper}' : l.playerNumber('${p.id}'),
                      style: context.text.titleSmall),
                  Text(teamName(l, job, p.team), style: context.text.bodySmall),
                ]),
              ),
              SizedBox(width: 72, child: StatValue(value: distance(l, p.distanceM).$1, unit: distance(l, p.distanceM).$2, label: l.distance)),
              const SizedBox(width: Space.sm),
              SizedBox(width: 64, child: StatValue(value: n1(p.topSpeed), label: l.kmh)),
              Icon(Icons.chevron_right_rounded, color: t.textTertiary),
            ]),
          ),
          const SizedBox(height: Space.sm + 2),
        ],
      ],
    );
  }
}

