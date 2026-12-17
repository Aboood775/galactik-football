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

class ReportScreen extends ConsumerStatefulWidget {
  const ReportScreen({super.key, required this.jobId});
  final String jobId;

  @override
  ConsumerState<ReportScreen> createState() => _ReportScreenState();
}

class _ReportScreenState extends ConsumerState<ReportScreen> {
  String? _lang;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = _lang ?? (Localizations.localeOf(context).languageCode == 'ar' ? 'ar' : 'en');
    final job = ref.watch(jobProvider(widget.jobId)).value;
    final report = ref.watch(reportProvider((id: widget.jobId, lang: lang)));
    final locale = Localizations.localeOf(context).languageCode;
    return DetailScaffold(
      header: PageHeader(
        title: l.reportTitle,
        subtitle: job == null ? null : '${matchTitle(l, job)} · ${shortDate(locale, job.createdAt)}',
        onBack: () => context.canPop() ? context.pop() : context.go('/'),
        trailing: Row(mainAxisSize: MainAxisSize.min, children: [
          AppChip(dense: true, label: l.langAr, selected: lang == 'ar', onTap: () => setState(() => _lang = 'ar')),
          const SizedBox(width: Space.xs),
          AppChip(dense: true, label: l.langEn, selected: lang == 'en', onTap: () => setState(() => _lang = 'en')),
        ]),
      ),
      body: report.when(
        loading: () => ListView(
          padding: const EdgeInsetsDirectional.all(Space.lg),
          children: [
            for (var i = 0; i < 4; i++) ...[
              const Skeleton(height: 16, width: 140),
              const SizedBox(height: Space.md),
              const Skeleton(height: 12),
              const SizedBox(height: Space.sm),
              const Skeleton(height: 12),
              const SizedBox(height: Space.sm),
              const Skeleton(height: 12, width: 200),
              const SizedBox(height: Space.xxl),
            ],
          ],
        ),
        error: (e, _) => Center(child: ErrorState(error: e, onRetry: () => ref.invalidate(reportProvider((id: widget.jobId, lang: lang))))),
        data: (md) => Directionality(
          textDirection: lang == 'ar' ? TextDirection.rtl : TextDirection.ltr,
          child: ListView(
            padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.xxxl),
            children: [
              ..._render(context, md),
              const SizedBox(height: Space.lg),
              Row(children: [
                Icon(Icons.verified_outlined, size: 16, color: context.tokens.brand),
                const SizedBox(width: Space.sm),
                Expanded(child: Text(l.reportFootnote, style: context.text.bodySmall)),
              ]),
            ],
          ),
        ),
      ),
    );
  }

  /// Small markdown renderer for what the report writer produces: ## headings,
  /// paragraphs, bullet lines, **bold**, and pipe tables.
  List<Widget> _render(BuildContext context, String md) {
    final out = <Widget>[];
    final lines = md.replaceAll('\r', '').split('\n');
    var para = <String>[];
    var table = <List<String>>[];
    var sectionChildren = <Widget>[];
    String? sectionTitle;

    void flushPara() {
      if (para.isEmpty) return;
      sectionChildren.add(Padding(
        padding: const EdgeInsetsDirectional.only(bottom: Space.md),
        child: _rich(context, para.join(' ')),
      ));
      para = [];
    }

    void flushTable() {
      if (table.isEmpty) return;
      sectionChildren.add(_Table(rows: table));
      table = [];
    }

    void flushSection() {
      flushPara();
      flushTable();
      if (sectionChildren.isEmpty && sectionTitle == null) return;
      out.add(Padding(
        padding: const EdgeInsetsDirectional.only(bottom: Space.md),
        child: AppCard(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (sectionTitle != null) ...[
              Text(sectionTitle!, style: context.text.titleMedium),
              const SizedBox(height: Space.md),
            ],
            ...sectionChildren,
          ]),
        ),
      ));
      sectionChildren = [];
      sectionTitle = null;
    }

    for (final raw in lines) {
      final line = raw.trim();
      if (line.startsWith('#')) {
        flushSection();
        sectionTitle = line.replaceFirst(RegExp(r'^#+\s*'), '');
      } else if (line.startsWith('|')) {
        flushPara();
        final cells = line.split('|').map((c) => c.trim()).toList();
        if (cells.length > 2) {
          final row = cells.sublist(1, cells.length - 1);
          if (!row.every((c) => RegExp(r'^:?-{2,}:?$').hasMatch(c))) table.add(row);
        }
      } else if (line.startsWith('- ') || line.startsWith('* ')) {
        flushPara();
        flushTable();
        sectionChildren.add(Padding(
          padding: const EdgeInsetsDirectional.only(bottom: Space.sm),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(
              padding: const EdgeInsetsDirectional.only(top: 9, end: Space.sm),
              child: Container(width: 5, height: 5, decoration: BoxDecoration(color: context.tokens.brand, shape: BoxShape.circle)),
            ),
            Expanded(child: _rich(context, line.substring(2))),
          ]),
        ));
      } else if (line.isEmpty) {
        flushPara();
        flushTable();
      } else {
        flushTable();
        para.add(line);
      }
    }
    flushSection();
    return out;
  }

  Widget _rich(BuildContext context, String text) {
    final parts = text.split('**');
    final base = context.text.bodyLarge?.copyWith(color: context.tokens.textSecondary);
    return Text.rich(TextSpan(children: [
      for (var i = 0; i < parts.length; i++)
        TextSpan(
          text: parts[i],
          style: i.isOdd ? base?.copyWith(color: context.tokens.text, fontWeight: FontWeight.w600) : base,
        ),
    ]));
  }
}

class _Table extends StatelessWidget {
  const _Table({required this.rows});
  final List<List<String>> rows;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final cols = rows.map((r) => r.length).fold(0, (a, b) => b > a ? b : a);
    return Container(
      decoration: BoxDecoration(borderRadius: BorderRadius.circular(Radii.md), border: Border.all(color: t.border)),
      clipBehavior: Clip.antiAlias,
      child: Column(children: [
        for (var r = 0; r < rows.length; r++)
          Container(
            color: r == 0 ? t.surface2 : null,
            padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.md, vertical: Space.sm + 2),
            decoration: null,
            child: Row(children: [
              for (var c = 0; c < cols; c++)
                Expanded(
                  flex: c == 0 ? 3 : 2,
                  child: Text(
                    c < rows[r].length ? rows[r][c].replaceAll('**', '') : '',
                    textAlign: c == 0 ? TextAlign.start : TextAlign.center,
                    style: (r == 0 ? context.text.labelMedium : context.text.bodyMedium)?.copyWith(
                      color: c == 0 || r == 0 ? t.text : (c == 1 ? t.team0 : (c == 2 ? t.team1 : t.text)),
                      fontWeight: r == 0 || c > 0 ? FontWeight.w600 : FontWeight.w400,
                    ),
                  ),
                ),
            ]),
          ),
      ]),
    );
  }
}
