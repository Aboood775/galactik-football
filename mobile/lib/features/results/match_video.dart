import 'package:material_ui/material_ui.dart';
import 'package:video_player/video_player.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/pressable.dart';
import '../../l10n/gen/app_localizations.dart';

/// Plays one of the analysis videos (annotated match or tactical map) inline.
class MatchVideo extends StatefulWidget {
  const MatchVideo({super.key, required this.url, this.aspect = 16 / 9, this.headers = const {}});
  final String? url;
  final Map<String, String> headers;
  final double aspect;

  @override
  State<MatchVideo> createState() => _MatchVideoState();
}

class _MatchVideoState extends State<MatchVideo> {
  VideoPlayerController? _c;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _open();
  }

  @override
  void didUpdateWidget(MatchVideo old) {
    super.didUpdateWidget(old);
    if (old.url != widget.url) {
      _c?.dispose();
      _c = null;
      _failed = false;
      _open();
    }
  }

  Future<void> _open() async {
    final url = widget.url;
    if (url == null) {
      setState(() => _failed = true);
      return;
    }
    final c = VideoPlayerController.networkUrl(Uri.parse(url), httpHeaders: widget.headers);
    _c = c;
    try {
      await c.initialize();
      await c.setLooping(true);
      await c.setVolume(0);
      if (mounted && _c == c) setState(() {});
    } catch (_) {
      if (mounted && _c == c) setState(() => _failed = true);
    }
  }

  @override
  void dispose() {
    _c?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final l = AppLocalizations.of(context);
    final c = _c;
    final ready = c != null && c.value.isInitialized;
    return ClipRRect(
      borderRadius: BorderRadius.circular(Radii.md),
      child: AspectRatio(
        aspectRatio: ready ? c.value.aspectRatio : widget.aspect,
        child: ColoredBox(
          color: t.pitch,
          child: _failed
              ? Center(
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    Icon(Icons.videocam_off_outlined, color: t.textTertiary),
                    const SizedBox(height: Space.sm),
                    Text(l.videoUnavailable, style: context.text.bodySmall),
                  ]),
                )
              : !ready
                  ? Center(child: CircularProgressIndicator(color: t.brand, strokeWidth: 2.4))
                  : Stack(
                      fit: StackFit.expand,
                      children: [
                        VideoPlayer(c),
                        Positioned.fill(
                          child: Pressable(
                            scale: 1,
                            onTap: () => setState(() => c.value.isPlaying ? c.pause() : c.play()),
                            child: AnimatedOpacity(
                              opacity: c.value.isPlaying ? 0 : 1,
                              duration: Motion.fast,
                              child: Center(
                                child: Container(
                                  width: 56,
                                  height: 56,
                                  decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.45), shape: BoxShape.circle),
                                  child: const Icon(Icons.play_arrow_rounded, color: Colors.white, size: 32),
                                ),
                              ),
                            ),
                          ),
                        ),
                        PositionedDirectional(
                          start: Space.sm,
                          end: Space.sm,
                          bottom: Space.sm,
                          child: ValueListenableBuilder<VideoPlayerValue>(
                            valueListenable: c,
                            builder: (context, v, _) => Row(children: [
                              Expanded(
                                child: ClipRRect(
                                  borderRadius: BorderRadius.circular(Radii.pill),
                                  child: VideoProgressIndicator(
                                    c,
                                    allowScrubbing: true,
                                    padding: EdgeInsets.zero,
                                    colors: VideoProgressColors(
                                      playedColor: t.brand,
                                      bufferedColor: Colors.white.withValues(alpha: 0.35),
                                      backgroundColor: Colors.white.withValues(alpha: 0.18),
                                    ),
                                  ),
                                ),
                              ),
                              const SizedBox(width: Space.sm),
                              Text(
                                '${clock(v.position.inMilliseconds / 1000)} / ${clock(v.duration.inMilliseconds / 1000)}',
                                textDirection: TextDirection.ltr,
                                style: context.text.labelSmall?.copyWith(color: Colors.white),
                              ),
                            ]),
                          ),
                        ),
                      ],
                    ),
        ),
      ),
    );
  }
}
