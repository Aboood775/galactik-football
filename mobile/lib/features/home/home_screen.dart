import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/backdrop.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/states.dart';
import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';
import '../matches/match_tile.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final jobs = ref.watch(jobsProvider);
    Future<void> refresh() async {
      ref.invalidate(jobsProvider);
      ref.invalidate(statsProvider);
      await ref.read(jobsProvider.future).catchError((_) => <Job>[]);
    }

    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: context.tokens.brand,
        onRefresh: refresh,
        child: ListView(
          padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, kNavClearance),
          children: [
            const _Greeting(),
            const SizedBox(height: Space.xl),
            jobs.when(
              loading: () => const CardSkeleton(height: 260),
              error: (e, _) => AppCard(child: ErrorState(error: e, onRetry: refresh, compact: true)),
              data: (list) => list.isEmpty
                  ? AppCard(
                      child: EmptyState(
                        title: l.emptyMatchesTitle,
                        body: l.emptyMatchesBody,
                        action: l.uploadFirst,
                        onAction: () => context.push('/upload'),
                      ),
                    )
                  : const _LatestCard(),
            ),
            if (jobs.value?.isNotEmpty ?? false) ...[
              SectionHeader(title: l.thisWeek),
              const _WeekTiles(),
              SectionHeader(title: l.recentMatches, action: l.seeAll, onAction: () => context.go('/matches')),
              for (final j in jobs.value!.take(4)) ...[
                MatchTile(job: j),
                const SizedBox(height: Space.md),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class _Greeting extends ConsumerWidget {
  const _Greeting();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(authStateProvider);
    final name = ref.read(authRepositoryProvider).displayName;
    final l = AppLocalizations.of(context);
    final hour = DateTime.now().hour;
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(hour < 12 ? l.greetingMorning : l.greetingEvening, style: context.text.bodyMedium),
              Text(name ?? l.greetingSub, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.headlineMedium),
            ],
          ),
        ),
        const BrandMark(size: 44),
      ],
    );
  }
}

class _LatestCard extends ConsumerWidget {
  const _LatestCard();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final latest = ref.watch(latestMatchProvider);
    final jobs = ref.watch(jobsProvider).value ?? const [];
    final active = jobs.where((j) => j.isActive).toList();

    return latest.when(
      loading: () => const CardSkeleton(height: 260),
      error: (e, _) => AppCard(child: ErrorState(error: e, onRetry: () => ref.invalidate(latestMatchProvider), compact: true)),
      data: (m) {
        if (m == null) {
          // nothing finished yet: show the match being analyzed
          return active.isEmpty ? const SizedBox.shrink() : MatchTile(job: active.first);
        }
        final s = m.stats;
        final top = s.topRunner;
        final fast = s.fastest;
        final passes = (s.teams[0].passes.completed ?? 0) + (s.teams[1].passes.completed ?? 0);
        return AppCard(
          onTap: () => context.push('/match/${m.job.id}'),
          padding: const EdgeInsetsDirectional.all(Space.xl),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                StatusBadge(label: '${l.latestMatch} · ${l.analysisReady}', color: t.brand, icon: Icons.check_circle_rounded),
                const Spacer(),
                Text(timeAgo(l, m.job.createdAt), style: context.text.bodySmall),
              ]),
              const SizedBox(height: Space.lg),
              Text(matchTitle(l, m.job), style: context.text.headlineSmall),
              const SizedBox(height: Space.xs),
              Text('${pitchLabel(l, m.job.pitch)} · ${l.analyzedSeconds(n0(s.durationS))}', style: context.text.bodySmall),
              const SizedBox(height: Space.xl),
              Row(children: [
                Text(pct(s.teams[0].possession), style: context.text.headlineSmall?.copyWith(color: t.team0)),
                Expanded(
                  child: Column(children: [
                    Text(l.possession, style: context.text.bodySmall),
                    const SizedBox(height: Space.sm),
                    Padding(
                      padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.md),
                      child: PossessionBar(team0: s.teams[0].possession ?? 50),
                    ),
                  ]),
                ),
                Text(pct(s.teams[1].possession), style: context.text.headlineSmall?.copyWith(color: t.team1)),
              ]),
              const SizedBox(height: Space.sm),
              Row(children: [
                Expanded(child: TeamLabel(name: teamName(l, m.job, 0), team: 0)),
                Expanded(
                  child: Align(
                    alignment: AlignmentDirectional.centerEnd,
                    child: TeamLabel(name: teamName(l, m.job, 1), team: 1, end: true),
                  ),
                ),
              ]),
              Padding(
                padding: const EdgeInsetsDirectional.symmetric(vertical: Space.lg),
                child: Divider(height: 1, color: t.border),
              ),
              Row(children: [
                Expanded(child: StatValue(value: n0(passes), label: l.completedPasses)),
                Expanded(child: StatValue(value: distance(l, top?.distanceM).$1, unit: distance(l, top?.distanceM).$2, label: l.mostDistance)),
                Expanded(child: StatValue(value: n1(fast?.topSpeed), label: l.topSpeedKmh)),
              ]),
              const SizedBox(height: Space.xl),
              PrimaryButton(
                label: l.seeFullAnalysis,
                icon: Icons.arrow_forward_rounded,
                onPressed: () => context.push('/match/${m.job.id}'),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _WeekTiles extends ConsumerWidget {
  const _WeekTiles();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final week = ref.watch(weekSummaryProvider);
    return week.when(
      loading: () => const Row(children: [
        Expanded(child: Skeleton(height: 110, radius: Radii.lg)),
        SizedBox(width: Space.md),
        Expanded(child: Skeleton(height: 110, radius: Radii.lg)),
        SizedBox(width: Space.md),
        Expanded(child: Skeleton(height: 110, radius: Radii.lg)),
      ]),
      error: (e, _) => const SizedBox.shrink(),
      data: (w) => Row(children: [
        Expanded(child: StatTile(value: n0(w.matches), label: l.matchesCount, icon: Icons.sports_soccer_rounded, color: t.brand)),
        const SizedBox(width: Space.md),
        Expanded(child: StatTile(value: n1(w.distanceKm), label: l.kmRun, icon: Icons.route_rounded, color: t.team0)),
        const SizedBox(width: Space.md),
        Expanded(child: StatTile(value: n0(w.sprints), label: l.sprints, icon: Icons.bolt_rounded, color: t.accent)),
      ]),
    );
  }
}
