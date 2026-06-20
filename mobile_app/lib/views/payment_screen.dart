import 'package:flutter/material.dart';

class PaymentScreen extends StatelessWidget {
  PaymentScreen({super.key});

  final String plateNumber = '30A-12345';
  final List<Map<String, dynamic>> plans = const [
    {'months': 1, 'price': 100000},
    {'months': 3, 'price': 270000},
    {'months': 6, 'price': 500000},
    {'months': 12, 'price': 950000},
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Gia hạn gói tháng')),
      body: ListView.builder(
        itemCount: plans.length,
        itemBuilder: (context, index) {
          final plan = plans[index];
          return ListTile(
            title: Text("Gói ${plan['months']} tháng"),
            subtitle: Text("Giá: ${plan['price']} VNĐ"),
            trailing: ElevatedButton(
              onPressed: () => _showQRCode(context, plan),
              child: const Text('Thanh toán'),
            ),
          );
        },
      ),
    );
  }

  void _showQRCode(BuildContext context, dynamic plan) {
    final int amount = plan['price'];
    final String note = "Gia han $plateNumber ${plan['months']} thang";
    final String qrUrl =
        'https://img.vietqr.io/image/mbbank-0325572100-compact.jpg'
        '?amount=$amount'
        '&addInfo=${Uri.encodeComponent(note)}'
        '&accountName=PHAN%20DINH%20LUYEN';

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => Padding(
        padding: const EdgeInsets.all(16.0),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text(
              'Quét mã để thanh toán',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 10),
            Image.network(
              qrUrl,
              loadingBuilder: (context, child, loadingProgress) {
                if (loadingProgress == null) return child;
                return const CircularProgressIndicator();
              },
            ),
            const SizedBox(height: 10),
            Text(
              'Số tiền: $amount VNĐ',
              style: const TextStyle(
                color: Colors.red,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.blue,
                  foregroundColor: Colors.white,
                ),
                onPressed: () {
                  Navigator.pop(context);
                },
                child: const Text('Tôi đã chuyển khoản'),
              ),
            ),
            const SizedBox(height: 20),
          ],
        ),
      ),
    );
  }
}
