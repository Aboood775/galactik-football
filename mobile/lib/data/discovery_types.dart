/// A laptop that answered the Wi-Fi discovery broadcast.
class FoundServer {
  const FoundServer({required this.name, required this.url});
  final String name;
  final String url;
}

/// UDP port the server listens on (`api.discovery_port` in configs/default.yaml).
const int kDiscoveryPort = 47800;
const String kDiscoveryMagic = 'GALACTIK_DISCOVER';
