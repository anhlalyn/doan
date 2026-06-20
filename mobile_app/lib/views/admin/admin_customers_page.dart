import 'package:flutter/material.dart';

import '../../services/admin_service.dart';

class AdminCustomersPage extends StatefulWidget {
  const AdminCustomersPage({super.key});

  @override
  State<AdminCustomersPage> createState() => _AdminCustomersPageState();
}

class _AdminCustomersPageState extends State<AdminCustomersPage> {
  final AdminService _adminService = AdminService();
  late Future<List<dynamic>> _customersFuture;

  @override
  void initState() {
    super.initState();
    _customersFuture = _adminService.getCustomers();
  }

  Future<void> _reload() async {
    final future = _adminService.getCustomers();
    setState(() {
      _customersFuture = future;
    });
    await future;
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<List<dynamic>>(
        future: _customersFuture,
        builder: (context, snapshot) {
          final customers = snapshot.data ?? [];
          if (customers.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const [
                SizedBox(height: 180),
                Center(child: Text('Chưa có khách hàng nào.')),
              ],
            );
          }

          return ListView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            itemCount: customers.length,
            itemBuilder: (context, index) {
              final customer = Map<String, dynamic>.from(
                customers[index] as Map,
              );
              final bool isAdmin = customer['is_admin'] == true;

              return Container(
                margin: const EdgeInsets.only(bottom: 12),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(18),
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
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            '${customer['full_name'] ?? 'Khách hàng'}',
                            style: const TextStyle(
                              fontSize: 18,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 5,
                          ),
                          decoration: BoxDecoration(
                            color: isAdmin
                                ? Colors.purple.shade50
                                : Colors.blue.shade50,
                            borderRadius: BorderRadius.circular(30),
                          ),
                          child: Text(
                            isAdmin ? 'Quản trị viên' : 'Khách hàng',
                            style: TextStyle(
                              color: isAdmin
                                  ? Colors.purple.shade700
                                  : Colors.blue.shade700,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text('Số điện thoại: ${customer['phone_number'] ?? '---'}'),
                    Text('Số xe đăng ký: ${customer['vehicle_count'] ?? 0}'),
                    Text(
                      'Hạn gói gần nhất: ${customer['latest_expiry_str'] ?? 'Chưa có'}',
                    ),
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}
