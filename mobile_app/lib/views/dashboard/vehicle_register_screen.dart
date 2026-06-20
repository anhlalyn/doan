import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/constants.dart';
import '../../services/api_service.dart';
import '../../services/auth_service.dart';

class VehicleRegisterScreen extends StatefulWidget {
  const VehicleRegisterScreen({super.key});

  @override
  State<VehicleRegisterScreen> createState() => _VehicleRegisterScreenState();
}

class _VehicleRegisterScreenState extends State<VehicleRegisterScreen> {
  final _plate = TextEditingController();
  bool isLoading = false;

  String _normalizePlate(String value) {
    return value.toUpperCase().replaceAll(RegExp(r'[^A-Z0-9]'), '');
  }

  Future<void> _submit() async {
    final plateText = _normalizePlate(_plate.text);
    if (plateText.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Vui lòng nhập biển số xe')),
      );
      return;
    }
    if (!RegExp(r'^\d{2}[A-Z0-9]{1,2}\d{4,6}$').hasMatch(plateText)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Bien so khong dung dinh dang')),
      );
      return;
    }

    setState(() => isLoading = true);

    try {
      final ownerName = await AuthService().getStoredFullName();
      final res = await ApiService().addVehicle(
        plateText,
        ownerName.isEmpty ? 'Chủ xe' : ownerName,
      );

      if (!mounted) return;

      if (res != null) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Đăng ký xe thành công'),
            backgroundColor: Colors.green,
          ),
        );
        Future.delayed(const Duration(milliseconds: 500), () {
          if (mounted) Navigator.pop(context, true);
        });
      } else {
        throw Exception('Server không phản hồi');
      }
    } catch (e) {
      if (!mounted) return;

      var errorMsg = 'Không thể kết nối server';
      if (e.toString().contains('401')) {
        errorMsg = 'Hết phiên đăng nhập, vui lòng đăng nhập lại';
      } else if (e.toString().contains('400')) {
        errorMsg = 'Biển số đã tồn tại hoặc sai định dạng';
      } else if (e.toString().toLowerCase().contains('timeout')) {
        errorMsg = 'Kết nối timeout';
      }

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(errorMsg), backgroundColor: Colors.red),
      );
    } finally {
      if (mounted) setState(() => isLoading = false);
    }
  }

  @override
  void dispose() {
    _plate.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Đăng ký xe'),
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            const SizedBox(height: 12),
            const Icon(
              Icons.app_registration_rounded,
              size: 84,
              color: AppColors.primary,
            ),
            const SizedBox(height: 24),
            TextField(
              controller: _plate,
              decoration: const InputDecoration(
                labelText: 'Biển số xe',
                hintText: 'VD: 61A-123.45',
                border: OutlineInputBorder(),
                prefixIcon: Icon(Icons.pin),
              ),
              textCapitalization: TextCapitalization.characters,
              autocorrect: false,
              inputFormatters: [
                FilteringTextInputFormatter.allow(RegExp(r'[A-Za-z0-9 .-]')),
                TextInputFormatter.withFunction((oldValue, newValue) {
                  return newValue.copyWith(text: newValue.text.toUpperCase());
                }),
              ],
            ),
            const SizedBox(height: 24),
            SizedBox(
              width: double.infinity,
              height: 52,
              child: ElevatedButton(
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppColors.primary,
                  foregroundColor: Colors.white,
                ),
                onPressed: isLoading ? null : _submit,
                child: isLoading
                    ? const SizedBox(
                        height: 24,
                        width: 24,
                        child: CircularProgressIndicator(color: Colors.white),
                      )
                    : const Text('Xác nhận đăng ký'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
