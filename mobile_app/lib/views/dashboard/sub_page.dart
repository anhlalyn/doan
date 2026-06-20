import 'package:flutter/material.dart';
import 'package:mobile_app/core/constants.dart';
import 'package:mobile_app/services/parking_service.dart';

class SubPage extends StatefulWidget {
  const SubPage({super.key});

  @override
  State<SubPage> createState() => _SubPageState();
}

class _SubPageState extends State<SubPage> {
  final ParkingService _parkingService = ParkingService();
  late Future<List<Map<String, dynamic>>> _plansFuture;
  bool _isRenewing = false;

  @override
  void initState() {
    super.initState();
    _plansFuture = _parkingService.fetchSubscriptionPlans();
  }

  Future<void> _refreshPlans() async {
    final future = _parkingService.fetchSubscriptionPlans();
    setState(() {
      _plansFuture = future;
    });
    await future;
  }

  String _formatCurrency(dynamic value) {
    final number = double.tryParse(value?.toString() ?? '0') ?? 0;
    final text = number.round().toString();
    final buffer = StringBuffer();

    for (var i = 0; i < text.length; i++) {
      if (i > 0 && (text.length - i) % 3 == 0) {
        buffer.write('.');
      }
      buffer.write(text[i]);
    }

    return buffer.toString();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<Map<String, dynamic>>>(
      future: _plansFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }

        final plans = snapshot.data ?? [];
        if (plans.isEmpty) {
          return RefreshIndicator(
            onRefresh: _refreshPlans,
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: const [
                SizedBox(height: 180),
                Center(child: Text('Chưa có gói đăng ký nào.')),
              ],
            ),
          );
        }

        return RefreshIndicator(
          onRefresh: _refreshPlans,
          child: GridView.builder(
            padding: const EdgeInsets.all(20),
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 2,
              crossAxisSpacing: 15,
              mainAxisSpacing: 15,
              childAspectRatio: 0.85,
            ),
            itemCount: plans.length,
            itemBuilder: (context, i) {
              final plan = plans[i];
              final name = plan['plan_name']?.toString() ?? 'Gói đăng ký';
              final monthsText = plan['months']?.toString() ?? '1';
              final priceText = _formatCurrency(plan['price']);
              final description = plan['description']?.toString() ?? '';

              return InkWell(
                onTap: () => _selectVehicleForRenewal(context, plan),
                child: Card(
                  elevation: 4,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                          Icons.workspace_premium,
                          color: AppColors.accent,
                          size: 50,
                        ),
                        const SizedBox(height: 10),
                        Text(
                          name,
                          textAlign: TextAlign.center,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 16,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          '$monthsText THÁNG',
                          style: const TextStyle(
                            fontWeight: FontWeight.w600,
                            fontSize: 14,
                          ),
                        ),
                        Text(
                          '$priceText đ',
                          style: const TextStyle(
                            color: AppColors.primary,
                            fontSize: 16,
                          ),
                        ),
                        const SizedBox(height: 5),
                        Text(
                          description,
                          textAlign: TextAlign.center,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 10,
                            color: Colors.grey,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              );
            },
          ),
        );
      },
    );
  }

  void _selectVehicleForRenewal(BuildContext context, dynamic plan) async {
    final vehicles = await _parkingService.fetchRegisteredVehicles(0);

    if (!mounted) return;

    if (vehicles.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Bạn chưa đăng ký xe nào!')),
      );
      return;
    }

    String? selectedPlate;

    showDialog(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('Chọn xe để gia hạn'),
          content: SizedBox(
            width: double.maxFinite,
            child: ListView.builder(
              shrinkWrap: true,
              itemCount: vehicles.length,
              itemBuilder: (context, index) {
                final vehicle = vehicles[index];
                return RadioListTile(
                  title: Text(vehicle.plateNumber),
                  subtitle: Text('Hết hạn: ${vehicle.expiryDate}'),
                  value: vehicle.plateNumber,
                  groupValue: selectedPlate,
                  selected: selectedPlate == vehicle.plateNumber,
                  selectedTileColor: Colors.green.withOpacity(0.15),
                  activeColor: AppColors.primary,
                  tileColor: selectedPlate == vehicle.plateNumber
                      ? Colors.green.withOpacity(0.1)
                      : null,
                  onChanged: (value) {
                    setState(() {
                      selectedPlate = value;
                    });
                  },
                );
              },
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Hủy'),
            ),
            TextButton(
              onPressed: () {
                Navigator.pop(context);
                if (selectedPlate != null) {
                  _showPaymentQR(context, plan, selectedPlate!);
                }
              },
              child: const Text(
                'Tiếp tục',
                style: TextStyle(color: Colors.blue),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showPaymentQR(BuildContext context, dynamic plan, String plateNumber) {
    final rawPrice = (double.tryParse(plan['price']?.toString() ?? '0') ?? 0)
        .round()
        .toString();
    final months = plan['months']?.toString() ?? '1';
    final priceText = _formatCurrency(plan['price']);
    final note = 'GIAHAN XE $plateNumber $months THANG';
    final qrUrl =
        'https://img.vietqr.io/image/mbbank-0325572100-compact.jpg'
        '?amount=$rawPrice'
        '&addInfo=${Uri.encodeComponent(note)}'
        '&accountName=PHAN%20DINH%20LUYEN';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) {
          return Container(
            height: 720,
            decoration: const BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.vertical(top: Radius.circular(30)),
            ),
            padding: const EdgeInsets.all(25),
            child: Column(
              children: [
                const Text(
                  'QUÉT MÃ THANH TOÁN',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
                ),
                const SizedBox(height: 10),
                Text(
                  'Xe: $plateNumber',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 15),
                Text(
                  'Số tiền: $priceText đ',
                  style: const TextStyle(
                    color: Colors.red,
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                  ),
                ),
                const SizedBox(height: 15),
                Center(
                  child: Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(20),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.08),
                          blurRadius: 10,
                          offset: const Offset(0, 4),
                        ),
                      ],
                    ),
                    child: Image.network(
                      qrUrl,
                      width: 220,
                      height: 220,
                      fit: BoxFit.contain,
                      errorBuilder: (context, error, stackTrace) => const Icon(
                        Icons.error,
                        color: Colors.red,
                        size: 36,
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.all(15),
                  decoration: BoxDecoration(
                    border: Border.all(color: Colors.grey[300]!, width: 2),
                    borderRadius: BorderRadius.circular(10),
                    color: Colors.grey[50],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'THÔNG TIN THANH TOÁN',
                        style: TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 14,
                        ),
                      ),
                      const SizedBox(height: 10),
                      _buildInfoRow('Ngân hàng:', 'MB Bank'),
                      _buildInfoRow('Số tài khoản:', '0325572100'),
                      _buildInfoRow('Chủ tài khoản:', 'PHAN DINH LUYEN'),
                      _buildInfoRow('Số tiền:', '$priceText đ'),
                      _buildInfoRow(
                        'Nội dung:',
                        'GIAHAN XE $plateNumber $months THANG',
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                const Text(
                  'Vui lòng quét mã QR bằng ứng dụng ngân hàng của bạn.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.grey, fontSize: 12),
                ),
                const Spacer(),
                SizedBox(
                  width: double.infinity,
                  height: 55,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: _isRenewing
                          ? Colors.grey
                          : AppColors.primary,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(15),
                      ),
                    ),
                    onPressed: _isRenewing
                        ? null
                        : () => _processRenewal(
                            context,
                            plateNumber,
                            int.tryParse(months) ?? 1,
                          ),
                    child: _isRenewing
                        ? const SizedBox(
                            height: 24,
                            width: 24,
                            child: CircularProgressIndicator(
                              color: Colors.white,
                            ),
                          )
                        : const Text(
                            'ĐÃ CHUYỂN KHOẢN',
                            style: TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Future<void> _processRenewal(
    BuildContext context,
    String plateNumber,
    int months,
  ) async {
    setState(() => _isRenewing = true);

    final result = await _parkingService.renewVehicle(plateNumber, months);

    if (!mounted) return;

    setState(() => _isRenewing = false);

    if (result != null) {
      Navigator.pop(context);
      final expiry = result['new_expiry_date']?.toString() ?? '';

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Đăng ký gói tháng thành công cho xe $plateNumber.\nHết hạn: $expiry',
          ),
          backgroundColor: Colors.green,
          duration: const Duration(seconds: 4),
        ),
      );
      await _refreshPlans();
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Gia hạn thất bại! Vui lòng thử lại.'),
          backgroundColor: Colors.red,
        ),
      );
    }
  }

  Widget _buildInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4.0),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 120,
            child: Text(
              label,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(fontSize: 12),
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ],
      ),
    );
  }
}
