import 'package:flutter/material.dart';

import '../../core/constants.dart';
import '../../services/admin_service.dart';

class AdminOverviewPage extends StatefulWidget {
  const AdminOverviewPage({super.key});

  @override
  State<AdminOverviewPage> createState() => _AdminOverviewPageState();
}

class _AdminOverviewPageState extends State<AdminOverviewPage> {
  final AdminService _adminService = AdminService();
  late Future<Map<String, dynamic>> _statsFuture;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _statsFuture = _adminService.getStats();
  }

  Future<void> _reload() async {
    final future = _adminService.getStats();
    setState(() {
      _statsFuture = future;
    });
    await future;
  }

  Future<void> _runAction(
    Future<bool> Function() action,
    String successText,
  ) async {
    setState(() => _busy = true);
    final ok = await action();
    if (!mounted) return;
    setState(() => _busy = false);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(ok ? successText : 'Không thực hiện được thao tác.'),
        backgroundColor: ok ? Colors.green : Colors.red,
      ),
    );
    if (ok) {
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<Map<String, dynamic>>(
        future: _statsFuture,
        builder: (context, snapshot) {
          final stats = snapshot.data ??
              {
                'registered_vehicles': 0,
                'cars_in_lot': 0,
                'today_logs': 0,
                'total_users': 0,
              };

          return ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              const Text(
                'Tổng quan hệ thống',
                style: TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.bold,
                  color: AppColors.primary,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Theo dõi nhanh trạng thái bãi xe và thực hiện thao tác điều khiển.',
                style: TextStyle(color: Colors.grey.shade700),
              ),
              const SizedBox(height: 16),
              GridView.count(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                childAspectRatio: 1.25,
                children: [
                  _buildStatCard(
                    'Xe đăng ký gói',
                    '${stats['registered_vehicles'] ?? 0}',
                    Icons.badge_outlined,
                    const Color(0xFFE8F0FE),
                    AppColors.primary,
                  ),
                  _buildStatCard(
                    'Xe trong bãi',
                    '${stats['cars_in_lot'] ?? 0}',
                    Icons.local_parking_rounded,
                    const Color(0xFFE8F7EF),
                    const Color(0xFF1F8B4C),
                  ),
                  _buildStatCard(
                    'Lượt hôm nay',
                    '${stats['today_logs'] ?? 0}',
                    Icons.history_toggle_off_rounded,
                    const Color(0xFFE8F7FB),
                    const Color(0xFF0B84A5),
                  ),
                  _buildStatCard(
                    'Tài khoản khách',
                    '${stats['total_users'] ?? 0}',
                    Icons.people_alt_rounded,
                    const Color(0xFFFFF4E5),
                    const Color(0xFFF29900),
                  ),
                ],
              ),
              const SizedBox(height: 18),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.05),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                    ),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Điều khiển nhanh',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: ElevatedButton.icon(
                            onPressed: _busy
                                ? null
                                : () => _runAction(
                                      _adminService.forceOpen,
                                      'Đã mở cổng khẩn cấp.',
                                    ),
                            icon: const Icon(Icons.lock_open_rounded),
                            label: const Text('Mở cổng'),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: Colors.redAccent,
                              foregroundColor: Colors.white,
                              minimumSize: const Size.fromHeight(48),
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: ElevatedButton.icon(
                            onPressed: _busy
                                ? null
                                : () => _runAction(
                                      _adminService.forceClose,
                                      'Đã đóng cổng.',
                                    ),
                            icon: const Icon(Icons.lock_rounded),
                            label: const Text('Đóng cổng'),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppColors.primary,
                              foregroundColor: Colors.white,
                              minimumSize: const Size.fromHeight(48),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 18),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF173B70), Color(0xFF2461B5)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(22),
                ),
                child: const Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Các khu vực quản lý trên mobile',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    SizedBox(height: 10),
                    Text(
                      '1. Tổng quan hệ thống\n2. Nhật ký xe ra vào\n3. Danh sách khách hàng\n4. Khách tháng\n5. Tạo gói và đăng ký cho khách',
                      style: TextStyle(color: Colors.white70, height: 1.5),
                    ),
                  ],
                ),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _buildStatCard(
    String title,
    String value,
    IconData icon,
    Color background,
    Color iconColor,
  ) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.05),
            blurRadius: 16,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(
            backgroundColor: background,
            foregroundColor: iconColor,
            child: Icon(icon),
          ),
          const Spacer(),
          Text(
            value,
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.bold,
              color: iconColor,
            ),
          ),
          const SizedBox(height: 4),
          Text(title, style: TextStyle(color: Colors.grey.shade700)),
        ],
      ),
    );
  }
}
