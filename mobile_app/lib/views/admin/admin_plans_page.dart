import 'package:flutter/material.dart';

import '../../core/constants.dart';
import '../../services/admin_service.dart';

class AdminPlansPage extends StatefulWidget {
  const AdminPlansPage({super.key});

  @override
  State<AdminPlansPage> createState() => _AdminPlansPageState();
}

class _AdminPlansPageState extends State<AdminPlansPage> {
  final AdminService _adminService = AdminService();
  late Future<List<dynamic>> _plansFuture;

  @override
  void initState() {
    super.initState();
    _plansFuture = _adminService.getPlans();
  }

  Future<void> _reload() async {
    final future = _adminService.getPlans();
    setState(() {
      _plansFuture = future;
    });
    await future;
  }

  Future<void> _showCreatePlanSheet() async {
    final name = TextEditingController();
    final months = TextEditingController();
    final price = TextEditingController();
    final description = TextEditingController();

    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) {
        return Padding(
          padding: EdgeInsets.only(
            left: 16,
            right: 16,
            top: 16,
            bottom: MediaQuery.of(context).viewInsets.bottom + 16,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text(
                'Tạo gói đăng ký',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 12),
              _input(name, 'Tên gói'),
              const SizedBox(height: 10),
              _input(months, 'Số tháng', keyboardType: TextInputType.number),
              const SizedBox(height: 10),
              _input(price, 'Giá tiền', keyboardType: TextInputType.number),
              const SizedBox(height: 10),
              _input(description, 'Mô tả'),
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  onPressed: () async {
                    final ok = await _adminService.createPlan(
                      planName: name.text.trim(),
                      months: int.tryParse(months.text.trim()) ?? 0,
                      price: double.tryParse(price.text.trim()) ?? 0,
                      description: description.text.trim(),
                    );
                    if (!mounted) return;
                    Navigator.pop(context);
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          ok
                              ? 'Đã tạo gói đăng ký mới.'
                              : 'Không tạo được gói đăng ký.',
                        ),
                        backgroundColor: ok ? Colors.green : Colors.red,
                      ),
                    );
                    if (ok) {
                      _reload();
                    }
                  },
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    foregroundColor: Colors.white,
                  ),
                  child: const Text('Lưu gói'),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Future<void> _showRegisterCustomerSheet(List<dynamic> plans) async {
    final fullName = TextEditingController();
    final phone = TextEditingController();
    final plate = TextEditingController();
    final owner = TextEditingController();
    final password = TextEditingController();
    int? planId = plans.isNotEmpty
        ? (Map<String, dynamic>.from(plans.first as Map)['id'] as int?)
        : null;

    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            return Padding(
              padding: EdgeInsets.only(
                left: 16,
                right: 16,
                top: 16,
                bottom: MediaQuery.of(context).viewInsets.bottom + 16,
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text(
                    'Đăng ký gói cho khách',
                    style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 12),
                  _input(fullName, 'Họ tên'),
                  const SizedBox(height: 10),
                  _input(
                    phone,
                    'Số điện thoại',
                    keyboardType: TextInputType.phone,
                  ),
                  const SizedBox(height: 10),
                  _input(plate, 'Biển số'),
                  const SizedBox(height: 10),
                  _input(owner, 'Tên chủ xe'),
                  const SizedBox(height: 10),
                  _input(password, 'Mật khẩu mặc định'),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<int>(
                    value: planId,
                    decoration: _inputDecoration('Chọn gói'),
                    items: plans.map((item) {
                      final plan = Map<String, dynamic>.from(item as Map);
                      return DropdownMenuItem<int>(
                        value: plan['id'] as int?,
                        child: Text(
                          '${plan['plan_name']} - ${plan['months']} tháng',
                        ),
                      );
                    }).toList(),
                    onChanged: (value) => setModalState(() => planId = value),
                  ),
                  const SizedBox(height: 14),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton(
                      onPressed: () async {
                        if (planId == null) return;
                        final result = await _adminService.registerCustomer(
                          fullName: fullName.text.trim(),
                          phoneNumber: phone.text.trim(),
                          plateNumber: plate.text.trim(),
                          ownerName: owner.text.trim(),
                          password: password.text.trim(),
                          planId: planId!,
                        );
                        if (!mounted) return;
                        Navigator.pop(context);
                        final ok = result != null;
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text(
                              ok
                                  ? 'Đã đăng ký gói cho ${result['plate_number']}.'
                                  : 'Không đăng ký được cho khách hàng.',
                            ),
                            backgroundColor: ok ? Colors.green : Colors.red,
                          ),
                        );
                      },
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.orange,
                        foregroundColor: Colors.white,
                      ),
                      child: const Text('Xác nhận đăng ký'),
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<List<dynamic>>(
        future: _plansFuture,
        builder: (context, snapshot) {
          final plans = snapshot.data ?? [];
          return ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Row(
                children: [
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: _showCreatePlanSheet,
                      icon: const Icon(Icons.add_card_rounded),
                      label: const Text('Tạo gói'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppColors.primary,
                        foregroundColor: Colors.white,
                        minimumSize: const Size.fromHeight(48),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: plans.isEmpty
                          ? null
                          : () => _showRegisterCustomerSheet(plans),
                      icon: const Icon(Icons.person_add_alt_1_rounded),
                      label: const Text('Đăng ký khách'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.orange,
                        foregroundColor: Colors.white,
                        minimumSize: const Size.fromHeight(48),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              if (plans.isEmpty)
                const Padding(
                  padding: EdgeInsets.only(top: 90),
                  child: Center(child: Text('Chưa có gói đăng ký nào.')),
                )
              else
                ...plans.map((item) {
                  final plan = Map<String, dynamic>.from(item as Map);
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
                        Text(
                          '${plan['plan_name'] ?? 'Gói đăng ký'}',
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Text('${plan['months'] ?? 0} tháng'),
                        Text('${plan['price'] ?? 0} VND'),
                        Text('${plan['description'] ?? 'Không có mô tả'}'),
                      ],
                    ),
                  );
                }),
            ],
          );
        },
      ),
    );
  }

  Widget _input(
    TextEditingController controller,
    String label, {
    TextInputType keyboardType = TextInputType.text,
  }) {
    return TextField(
      controller: controller,
      keyboardType: keyboardType,
      decoration: _inputDecoration(label),
    );
  }

  InputDecoration _inputDecoration(String label) {
    return InputDecoration(
      labelText: label,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
    );
  }
}
