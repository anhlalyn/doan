import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../models/user_profile.dart';
import 'api_service.dart';

class AuthService {
  final ApiService _api = ApiService();
  final _storage = const FlutterSecureStorage();

  Future<Map<String, dynamic>?> login(String phone, String password) async {
    try {
      final cleanPhone = phone.trim();
      final cleanPassword = password.trim();
      final Response res = await _api.send.post(
        '/auth/login',
        data: {'phone': cleanPhone, 'password': cleanPassword},
      );

      if (res.statusCode == 200) {
        final String token = res.data['access_token'].toString();
        final int customerId = res.data['customer_id'] ?? 0;
        final String fullName = res.data['full_name']?.toString() ?? '';
        final String phoneNumber =
            res.data['phone_number']?.toString() ?? cleanPhone;
        final bool isAdmin = res.data['is_admin'] == true;

        await _storage.write(key: 'access_token', value: token);
        await _storage.write(key: 'customer_id', value: customerId.toString());
        await _storage.write(key: 'full_name', value: fullName);
        await _storage.write(key: 'phone_number', value: phoneNumber);
        await _storage.write(key: 'is_admin', value: isAdmin.toString());
        return {
          'success': true,
          'is_admin': isAdmin,
          'customer_id': customerId,
          'full_name': fullName,
        };
      }
    } catch (e) {
      print('Loi dang nhap: $e');
    }
    return null;
  }

  Future<bool> register(String phone, String password, String fullName) async {
    try {
      final Response res = await _api.send.post(
        '/auth/register',
        data: {'phone': phone, 'password': password, 'full_name': fullName},
      );
      return res.statusCode == 201 || res.statusCode == 200;
    } catch (e) {
      print('Loi dang ky tai khoan: $e');
      return false;
    }
  }

  Future<bool> registerVehicle(String plateNumber, String vehicleType) async {
    try {
      final String? token = await _storage.read(key: 'access_token');

      final Response res = await _api.send.post(
        '/history/register-vehicle',
        data: {'plate_number': plateNumber, 'vehicle_type': vehicleType},
        options: Options(headers: {'Authorization': 'Bearer $token'}),
      );
      return res.statusCode == 201 || res.statusCode == 200;
    } catch (e) {
      print('Loi dang ky xe: $e');
      return false;
    }
  }

  Future<void> logout() async {
    await _storage.delete(key: 'jwt');
    await _storage.delete(key: 'access_token');
    await _storage.delete(key: 'customer_id');
    await _storage.delete(key: 'full_name');
    await _storage.delete(key: 'phone_number');
    await _storage.delete(key: 'is_admin');
  }

  Future<bool> getStoredIsAdmin() async {
    return (await _storage.read(key: 'is_admin')) == 'true';
  }

  Future<bool> hasStoredSession() async {
    final token = await _storage.read(key: 'access_token');
    return token != null && token.isNotEmpty;
  }

  Future<void> forgotPassword(String phone) async {
    try {
      await _api.send.post('/auth/forgot-password', data: {'phone': phone});
    } catch (e) {
      print('Loi quen mat khau: $e');
    }
  }

  Future<String> getStoredFullName() async {
    return (await _storage.read(key: 'full_name')) ?? '';
  }

  Future<String> getStoredPhoneNumber() async {
    return (await _storage.read(key: 'phone_number')) ?? '';
  }

  Future<UserProfile?> getProfile() async {
    try {
      final res = await _api.send.get(
        '/profile/me',
        options: await _api.authOptions(),
      );

      if (res.statusCode == 200) {
        final profile = UserProfile.fromJson(
          Map<String, dynamic>.from(res.data as Map),
        );
        await _storage.write(key: 'full_name', value: profile.fullName);
        await _storage.write(key: 'phone_number', value: profile.phoneNumber);
        return profile;
      }
    } catch (e) {
      print('Loi lay profile: $e');
    }
    return null;
  }

  Future<bool> changePassword(String currentPassword, String newPassword) async {
    try {
      final res = await _api.send.post(
        '/profile/change-password',
        data: {
          'current_password': currentPassword,
          'new_password': newPassword,
        },
        options: await _api.authOptions(),
      );
      return res.statusCode == 200;
    } catch (e) {
      print('Loi doi mat khau: $e');
      return false;
    }
  }
}
