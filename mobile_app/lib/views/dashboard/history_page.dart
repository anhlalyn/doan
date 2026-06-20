import 'dart:async';

import 'package:flutter/material.dart';

import '../../services/api_service.dart';

class HistoryPage extends StatefulWidget {
  const HistoryPage({super.key});

  @override
  State<HistoryPage> createState() => _HistoryPageState();
}

class _HistoryPageState extends State<HistoryPage> {
  Future<List<dynamic>>? _historyFuture;
  Timer? _autoRefreshTimer;
  bool _authExpiredShown = false;
  bool _hasLoadedInitialLogs = false;
  final Map<String, bool> _knownLogStates = {};

  @override
  void initState() {
    super.initState();
    _refreshData();
    _autoRefreshTimer = Timer.periodic(const Duration(seconds: 5), (_) {
      if (mounted) {
        _refreshData(showLoader: false);
      }
    });
  }

  @override
  void dispose() {
    _autoRefreshTimer?.cancel();
    super.dispose();
  }

  Future<void> _refreshData({bool showLoader = true}) async {
    final future = _loadLogs();
    if (showLoader) {
      setState(() {
        _historyFuture = future;
      });
      return;
    }

    final logs = await future;
    if (!mounted) return;
    setState(() {
      _historyFuture = Future<List<dynamic>>.value(logs);
    });
  }

  Future<List<dynamic>> _loadLogs() async {
    try {
      final logs = await ApiService().getLogs();
      _showVehicleNotifications(logs);
      return logs;
    } on AuthExpiredException {
      _autoRefreshTimer?.cancel();
      if (mounted && !_authExpiredShown) {
        _authExpiredShown = true;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'),
            backgroundColor: Colors.red,
            duration: Duration(seconds: 4),
          ),
        );
      }
      return [];
    }
  }

  void _showVehicleNotifications(List<dynamic> logs) {
    final currentStates = <String, bool>{};
    final notifications = <String>[];

    for (final item in logs) {
      final log = Map<String, dynamic>.from(item as Map);
      final id = (log['id'] ?? log['entry_time'] ?? log['plate_number'])
          .toString();
      final plate = (log['plate_number'] ?? 'N/A').toString();
      final isInside = log['is_inside'] == true;
      currentStates[id] = isInside;

      if (!_hasLoadedInitialLogs) continue;

      final oldState = _knownLogStates[id];
      if (oldState == null) {
        notifications.add(
          isInside ? 'Xe $plate vừa vào bãi.' : 'Xe $plate vừa ra khỏi bãi.',
        );
      } else if (oldState == true && isInside == false) {
        notifications.add('Xe $plate vừa ra khỏi bãi.');
      }
    }

    _knownLogStates
      ..clear()
      ..addAll(currentStates);

    if (!_hasLoadedInitialLogs) {
      _hasLoadedInitialLogs = true;
      return;
    }

    if (!mounted || notifications.isEmpty) return;

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(notifications.take(3).join('\n')),
        backgroundColor: Colors.blue.shade700,
        duration: const Duration(seconds: 4),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text("Lịch sử xe ra vào"),
        centerTitle: true,
        elevation: 0,
      ),
      body: RefreshIndicator(
        onRefresh: _refreshData,
        child: FutureBuilder<List<dynamic>>(
          future: _historyFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator());
            }

            if (snapshot.hasError) {
              return Center(child: Text("Lỗi kết nối: ${snapshot.error}"));
            }

            final logs = snapshot.data ?? [];
            if (logs.isEmpty) {
              return const Center(child: Text("Chưa có dữ liệu lịch sử."));
            }

            return ListView.builder(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(12),
              itemCount: logs.length,
              itemBuilder: (context, index) {
                final log = Map<String, dynamic>.from(logs[index] as Map);
                final bool isInGarage = log['is_inside'] == true;

                return Card(
                  elevation: 3,
                  margin: const EdgeInsets.only(bottom: 12),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(15),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Text(
                                (log['plate_number'] ?? 'N/A').toString(),
                                style: const TextStyle(
                                  fontSize: 18,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.blue,
                                ),
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 5,
                              ),
                              decoration: BoxDecoration(
                                color: isInGarage
                                    ? Colors.green.shade100
                                    : Colors.grey.shade200,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Text(
                                isInGarage ? "TRONG BÃI" : "ĐÃ RA",
                                style: TextStyle(
                                  color: isInGarage
                                      ? Colors.green.shade700
                                      : Colors.grey.shade700,
                                  fontSize: 10,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Align(
                          alignment: Alignment.centerLeft,
                          child: Text(
                            "Loại xe: ${(log['vehicle_type'] ?? '---').toString()}",
                            style: TextStyle(
                              fontSize: 12,
                              color: Colors.grey.shade600,
                            ),
                          ),
                        ),
                        const Divider(height: 25),
                        Row(
                          children: [
                            _buildTimeInfo(
                              Icons.login,
                              "Giờ vào",
                              (log['entry_time'] ?? '---').toString(),
                              Colors.blue,
                            ),
                            const Icon(
                              Icons.arrow_forward,
                              color: Colors.grey,
                              size: 16,
                            ),
                            _buildTimeInfo(
                              Icons.logout,
                              "Giờ ra",
                              isInGarage
                                  ? "Đang trong bãi"
                                  : (log['exit_time'] ?? '---').toString(),
                              Colors.orange,
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }

  Widget _buildTimeInfo(
    IconData icon,
    String label,
    String time,
    Color color,
  ) {
    return Expanded(
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, size: 16, color: color),
              const SizedBox(width: 4),
              Text(
                label,
                style: const TextStyle(fontSize: 12, color: Colors.grey),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            time,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
          ),
        ],
      ),
    );
  }
}
