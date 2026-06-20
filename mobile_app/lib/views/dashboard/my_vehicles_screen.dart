import 'package:flutter/material.dart';

import '../../models/vehicle_model.dart';
import '../../services/parking_service.dart';

class MyVehiclesScreen extends StatefulWidget {
  final VoidCallback? onRefresh;

  const MyVehiclesScreen({super.key, this.onRefresh});

  @override
  State<MyVehiclesScreen> createState() => MyVehiclesScreenState();
}

class MyVehiclesScreenState extends State<MyVehiclesScreen> {
  late Future<List<RegisteredVehicle>> _vehiclesFuture;

  @override
  void initState() {
    super.initState();
    _loadVehicles();
    widget.onRefresh?.call();
  }

  void _loadVehicles() {
    setState(() {
      _vehiclesFuture = ParkingService().fetchRegisteredVehicles(0);
    });
  }

  void reloadVehicles() {
    _loadVehicles();
  }

  void _deleteVehicle(String plateNumber) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Xóa xe?'),
        content: Text('Bạn có chắc muốn xóa xe $plateNumber?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Hủy'),
          ),
          TextButton(
            onPressed: () async {
              Navigator.pop(context);

              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text('Đang xóa xe...'),
                  duration: Duration(seconds: 2),
                ),
              );

              final success = await ParkingService().deleteVehicle(plateNumber);

              if (!mounted) return;

              if (success) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content: Text('Xóa xe thành công!'),
                    backgroundColor: Colors.green,
                    duration: Duration(seconds: 2),
                  ),
                );
                _loadVehicles();
              } else {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content: Text('Xóa xe thất bại!'),
                    backgroundColor: Colors.red,
                    duration: Duration(seconds: 2),
                  ),
                );
              }
            },
            child: const Text('Xóa', style: TextStyle(color: Colors.red)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(foregroundColor: Colors.white),
      body: RefreshIndicator(
        onRefresh: () async {
          _loadVehicles();
          await _vehiclesFuture;
        },
        child: FutureBuilder<List<RegisteredVehicle>>(
          future: _vehiclesFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator());
            }

            if (snapshot.hasError) {
              return const Center(child: Text('Đã xảy ra lỗi kết nối!'));
            }

            if (!snapshot.hasData || snapshot.data!.isEmpty) {
              return Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Icon(
                      Icons.directions_car,
                      size: 80,
                      color: Colors.grey,
                    ),
                    const SizedBox(height: 20),
                    const Text('Bạn chưa đăng ký xe nào.'),
                    const SizedBox(height: 20),
                    ElevatedButton.icon(
                      onPressed: _loadVehicles,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Tải lại'),
                    ),
                  ],
                ),
              );
            }

            final vehicles = snapshot.data!;
            return ListView.builder(
              itemCount: vehicles.length,
              itemBuilder: (context, index) {
                final vehicle = vehicles[index];
                return Card(
                  margin: const EdgeInsets.symmetric(
                    horizontal: 15,
                    vertical: 8,
                  ),
                  elevation: 3,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: ListTile(
                    leading: const Icon(
                      Icons.directions_car,
                      color: Color(0xFF1A3D6E),
                    ),
                    title: Text(
                      vehicle.plateNumber,
                      style: const TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 18,
                      ),
                    ),
                    subtitle: Text(
                      'Chủ xe: ${vehicle.ownerName}\n'
                      'Hết hạn: ${vehicle.expiryDate}',
                    ),
                    isThreeLine: true,
                    trailing: PopupMenuButton(
                      onSelected: (value) {
                        if (value == 'delete') {
                          _deleteVehicle(vehicle.plateNumber);
                        }
                      },
                      itemBuilder: (context) => const [
                        PopupMenuItem(
                          value: 'delete',
                          child: Row(
                            children: [
                              Icon(Icons.delete, color: Colors.red),
                              SizedBox(width: 10),
                              Text(
                                'Xóa xe',
                                style: TextStyle(color: Colors.red),
                              ),
                            ],
                          ),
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
}
