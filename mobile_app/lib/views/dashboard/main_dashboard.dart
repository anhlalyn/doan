import 'package:flutter/material.dart';

import '../../core/constants.dart';
import '../../services/auth_service.dart';
import '../auth/login_screen.dart';
import 'history_page.dart';
import 'my_vehicles_screen.dart';
import 'profile_screen.dart';
import 'sub_page.dart';
import 'vehicle_register_screen.dart';

class MainDashboard extends StatefulWidget {
  const MainDashboard({super.key});

  @override
  State<MainDashboard> createState() => _MainDashboardState();
}

class _MainDashboardState extends State<MainDashboard> {
  int _tabIndex = 0;
  final _myVehiclesKey = GlobalKey<MyVehiclesScreenState>();

  List<Widget> get _screens => [
        const HistoryPage(),
        MyVehiclesScreen(key: _myVehiclesKey),
        const SubPage(),
        const ProfileScreen(),
      ];

  Future<void> _logout() async {
    await AuthService().logout();
    if (!mounted) return;
    Navigator.pushAndRemoveUntil(
      context,
      MaterialPageRoute(builder: (_) => const LoginScreen()),
      (route) => false,
    );
  }

  @override
  Widget build(BuildContext context) {
    final screens = _screens;
    final safeIndex = screens.isEmpty
        ? 0
        : _tabIndex.clamp(0, screens.length - 1);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        title: Text(_titleForIndex(safeIndex)),
        actions: [
          IconButton(
            onPressed: _logout,
            icon: const Icon(Icons.logout_rounded),
          ),
        ],
      ),
      body: IndexedStack(index: safeIndex, children: screens),
      floatingActionButton: (safeIndex == 0 || safeIndex == 1)
          ? FloatingActionButton.extended(
              onPressed: () async {
                final result = await Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => const VehicleRegisterScreen(),
                  ),
                );
                if (result == true) {
                  _myVehiclesKey.currentState?.reloadVehicles();
                }
              },
              label: const Text('Đăng ký xe'),
              icon: const Icon(Icons.add_circle),
              backgroundColor: AppColors.primary,
              foregroundColor: Colors.white,
            )
          : null,
      bottomNavigationBar: BottomNavigationBar(
        currentIndex: safeIndex,
        onTap: (index) => setState(() => _tabIndex = index),
        selectedItemColor: AppColors.primary,
        unselectedItemColor: Colors.grey[600],
        type: BottomNavigationBarType.fixed,
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.history_rounded),
            label: 'Lịch sử',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.directions_car_filled_rounded),
            label: 'Xe của tôi',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.account_balance_wallet_rounded),
            label: 'Gia hạn',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.person_outline_rounded),
            label: 'Hồ sơ',
          ),
        ],
      ),
    );
  }

  String _titleForIndex(int index) {
    switch (index) {
      case 0:
        return 'Lịch sử';
      case 1:
        return 'Xe của tôi';
      case 2:
        return 'Gia hạn';
      case 3:
        return 'Hồ sơ';
      default:
        return 'BDU Parking';
    }
  }
}
