import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/states.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

/// Totals over every analyzed match and the fastest players seen.
class StatsScreen extends ConsumerWidget {
  const StatsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final sum = ref.watch(allTimeSummaryProvider);
    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: t.brand,
        onRefresh: () async {
          ref.invalidate(jobsProvider);
          ref.invalidate(statsProvider);
        },
        child: ListView(
          padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.lg, Space.lg, kNavClearance),
          children: [
            Text(l.statsTitle, style: context.text.headlineMedium),
            const SizedBox(height: Space.xs),
            Text(l.totals, style: context.text.bodyMedium),
            const SizedBox(height: Space.xl),
            ...sum.when(
              loading: () => [
                const Row(children: [
                  Expanded(child: Skeleton(height: 110, radius: Radii.lg)),
                  SizedBox(width: Space.md),
                  Expanded(child: Skeleton(height: 110, radius: Radii.lg)),
                ]),
                const SizedBox(height: Space.md),
                const CardSkeleton(height: 240),
              ],
              error: (e, _) => [ErrorState(error: e, onRetry: () => ref.invalidate(jobsProvider))],
              data: (s) => s.matches == 0
                  ? [
                      EmptyState(
                        title: l.emptyMatchesTitle,
                        body: l.emptyMatchesBody,
                        action: l.uploadFirst,
                        onAction: () => context.push('/upload'),
                      ),
                    ]
                  : [
                      Row(children: [
                        Expanded(child: StatTile(value: n0(s.matches), label: l.matchesAnalyzed, icon: Icons.sports_soccer_rounded, color: t.brand)),
                        const SizedBox(width: Space.md),
                        Expanded(child: StatTile(value: n1(s.distanceKm), unit: l.km, label: l.kmRun, icon: Icons.route_rounded, color: t.team0)),
                      ]),
                      const SizedBox(height: Space.md),
                      Row(children: [
                        Expanded(child: StatTile(value: n0(s.sprints), label: l.sprints, icon: Icons.bolt_rounded, color: t.accent)),
                        const SizedBox(width: Space.md),
                        Expanded(child: StatTile(value: pct(s.avgPossessionTeam0), label: l.avgPossession, icon: Icons.pie_chart_rounded, color: t.team1)),
                      ]),
                      SectionHeader(title: l.fastestPlayers),
                      AppCard(
                        padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg, vertical: Space.sm),
                        child: Column(children: [
                          for (var i = 0; i < s.fastest.length; i++) ...[
                            if (i > 0) Divider(height: 1, color: t.border),
                            InkWell(
                              onTap: () => context.push('/match/${s.fastest[i].job.id}/player/${s.fastest[i].player.id}'),
                              child: ConstrainedBox(
                                constraints: const BoxConstraints(minHeight: 60),
                                child: Row(children: [
                                  SizedBox(
                                    width: 28,
                                    child: Text('${i + 1}', style: context.text.titleMedium?.copyWith(color: i == 0 ? t.accent : t.textTertiary)),
                                  ),
                                  Container(width: 8, height: 8, decoration: BoxDecoration(color: t.team(s.fastest[i].player.team), shape: BoxShape.circle)),
                                  const SizedBox(width: Space.md),
                                  Expanded(
                                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                                      Text(l.playerNumber('${s.fastest[i].player.id}'), style: context.text.titleSmall),
                                      Text(matchTitle(l, s.fastest[i].job), maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.bodySmall),
                                    ]),
                                  ),
                                  Text('${n1(s.fastest[i].player.topSpeed)} ${l.kmh}',
                                      textDirection: TextDirection.ltr, style: context.text.titleSmall),
                                ]),
                              ),
                            ),
                          ],
                        ]),
                      ),
                    ],
            ),
          ],
        ),
      ),
    );
  }
}
