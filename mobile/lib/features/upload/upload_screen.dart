import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/pressable.dart';
import '../../core/widgets/states.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';

class UploadScreen extends ConsumerStatefulWidget {
  const UploadScreen({super.key});

  @override
  ConsumerState<UploadScreen> createState() => _UploadScreenState();
}

class _UploadScreenState extends ConsumerState<UploadScreen> {
  XFile? _video;
  int? _bytes;
  String _pitch = 'five_a_side';
  final _teamA = TextEditingController();
  final _teamB = TextEditingController();
  double? _progress;

  @override
  void dispose() {
    _teamA.dispose();
    _teamB.dispose();
    super.dispose();
  }

  Future<void> _set(XFile? f) async {
    if (f == null) return;
    final size = await f.length();
    if (!mounted) return;
    setState(() {
      _video = f;
      _bytes = size;
    });
  }

  Future<void> _pickGallery() async {
    final f = await FilePicker.pickFile(type: FileType.video);
    await _set(f?.xFile);
  }

  Future<void> _record() async => _set(await ImagePicker().pickVideo(source: ImageSource.camera));

  Future<void> _start() async {
    final l = AppLocalizations.of(context);
    final video = _video;
    if (video == null) {
      showAppSnack(context, l.pickVideoFirst, error: true);
      return;
    }
    setState(() => _progress = 0);
    try {
      final job = await ref.read(repositoryProvider).upload(
            video: video,
            pitch: _pitch,
            teamA: _teamA.text,
            teamB: _teamB.text,
            onProgress: (p) {
              if (mounted) setState(() => _progress = p);
            },
          );
      ref.invalidate(jobsProvider);
      if (mounted) context.pushReplacement('/match/${job.id}/processing');
    } catch (e) {
      if (!mounted) return;
      setState(() => _progress = null);
      showAppSnack(context, ErrorState.message(l, e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final busy = _progress != null;
    final camera = !kIsWeb;
    return DetailScaffold(
      header: PageHeader(title: l.uploadTitle, onBack: busy ? null : () => context.pop()),
      body: ListView(
        padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.xl),
        children: [
          AnimatedSwitcher(
            duration: Motion.normal,
            child: _video == null
                ? _PickArea(key: const ValueKey('pick'), onTap: busy ? null : _pickGallery)
                : AppCard(
                    key: const ValueKey('file'),
                    child: Row(children: [
                      IconTile(icon: Icons.movie_rounded, color: t.brand, size: 52),
                      const SizedBox(width: Space.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(_video!.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.titleSmall),
                            const SizedBox(height: 2),
                            Text(l.videoSizeMb(n0((_bytes ?? 0) / (1024 * 1024))), style: context.text.bodySmall),
                          ],
                        ),
                      ),
                      if (!busy) TextButton(onPressed: _pickGallery, child: Text(l.changeVideo, style: TextStyle(color: t.brand))),
                    ]),
                  ),
          ),
          const SizedBox(height: Space.md),
          Row(children: [
            Expanded(child: SecondaryButton(label: l.fromGallery, icon: Icons.photo_library_outlined, onPressed: busy ? () {} : _pickGallery)),
            if (camera) ...[
              const SizedBox(width: Space.md),
              Expanded(child: SecondaryButton(label: l.recordNow, icon: Icons.videocam_outlined, onPressed: busy ? () {} : _record)),
            ],
          ]),
          SectionHeader(title: l.pitchType),
          Row(children: [
            Expanded(child: _PitchOption(title: l.pitchFive, size: l.pitchFiveSize, selected: _pitch == 'five_a_side', onTap: () => setState(() => _pitch = 'five_a_side'))),
            const SizedBox(width: Space.md),
            Expanded(child: _PitchOption(title: l.pitchFull, size: l.pitchFullSize, selected: _pitch == 'full', onTap: () => setState(() => _pitch = 'full'))),
          ]),
          SectionHeader(title: l.teams),
          _TeamField(controller: _teamA, hint: l.teamAHint, color: t.team0, enabled: !busy),
          const SizedBox(height: Space.md),
          _TeamField(controller: _teamB, hint: l.teamBHint, color: t.team1, enabled: !busy),
          const SizedBox(height: Space.xl),
          Container(
            padding: const EdgeInsetsDirectional.all(Space.md + 2),
            decoration: BoxDecoration(color: t.accentSoft, borderRadius: BorderRadius.circular(Radii.md)),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.lightbulb_outline_rounded, size: 20, color: t.accent),
                const SizedBox(width: Space.sm + 2),
                Expanded(child: Text(l.uploadTip, style: context.text.bodyMedium?.copyWith(color: t.text))),
              ],
            ),
          ),
        ],
      ),
      bottom: PrimaryButton(
        label: busy ? l.uploading(n0((_progress ?? 0) * 100)) : l.startAnalysis,
        icon: Icons.auto_awesome_rounded,
        progress: _progress,
        loading: busy,
        onPressed: _video == null ? null : _start,
      ),
    );
  }
}

class _PickArea extends StatelessWidget {
  const _PickArea({super.key, required this.onTap});
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final body = Container(
      height: 168,
      width: double.infinity,
      decoration: BoxDecoration(
        color: t.brandSoft,
        borderRadius: BorderRadius.circular(Radii.lg),
        border: Border.all(color: t.brand.withValues(alpha: 0.35), width: 1.4),
      ),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(color: t.brand, shape: BoxShape.circle),
            child: Icon(Icons.upload_rounded, color: t.onBrand, size: 28),
          ),
          const SizedBox(height: Space.md),
          Text(l.chooseVideoTitle, style: context.text.titleMedium),
          const SizedBox(height: Space.xs),
          Text(l.chooseVideoBody, textAlign: TextAlign.center, style: context.text.bodySmall),
        ],
      ),
    );
    return onTap == null ? body : Pressable(onTap: onTap!, child: body);
  }
}

class _PitchOption extends StatelessWidget {
  const _PitchOption({required this.title, required this.size, required this.selected, required this.onTap});
  final String title;
  final String size;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Pressable(
      onTap: onTap,
      child: AnimatedContainer(
        duration: Motion.fast,
        curve: Motion.curve,
        padding: const EdgeInsetsDirectional.all(Space.lg),
        decoration: BoxDecoration(
          color: selected ? t.brandSoft : t.card,
          borderRadius: BorderRadius.circular(Radii.lg),
          border: Border.all(color: selected ? t.brand : t.border, width: selected ? 1.6 : 1),
        ),
        child: Row(children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: context.text.titleSmall),
                const SizedBox(height: 2),
                Text(size, style: context.text.bodySmall),
              ],
            ),
          ),
          AnimatedContainer(
            duration: Motion.fast,
            width: 22,
            height: 22,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(color: selected ? t.brand : t.borderStrong, width: selected ? 6 : 1.6),
            ),
          ),
        ]),
      ),
    );
  }
}

class _TeamField extends StatelessWidget {
  const _TeamField({required this.controller, required this.hint, required this.color, required this.enabled});
  final TextEditingController controller;
  final String hint;
  final Color color;
  final bool enabled;

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: controller,
      enabled: enabled,
      maxLength: 40,
      textInputAction: TextInputAction.next,
      style: context.text.bodyLarge,
      decoration: InputDecoration(
        hintText: hint,
        counterText: '',
        prefixIcon: Padding(
          padding: const EdgeInsetsDirectional.only(start: Space.lg, end: Space.sm),
          child: Icon(Icons.shield_rounded, color: color, size: 20),
        ),
        prefixIconConstraints: const BoxConstraints(minWidth: 44, minHeight: 44),
      ),
    );
  }
}
