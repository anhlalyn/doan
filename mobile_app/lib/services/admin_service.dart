import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../core/constants.dart';

class AdminService {
  final FlutterSecureStorage _storage = const FlutterSecureStorage();
  final Dio _dio = Dio(
    BaseOptions(
      baseUrl: BASE_URL,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 10),
    ),
  );

  Future<Options> _authOptions() async {
    final token = await _storage.read(key: 'access_token');
    return Options(
      headers: {
        'Authorization': 'Bearer ${token ?? ''}',
        'Content-Type': 'application/json',
      },
    );
  }

  Future<Map<String, dynamic>> getStats() async {
    try {
      final response = await _dio.get('/stats', options: await _authOptions());
      return Map<String, dynamic>.from(response.data as Map);
    } catch (_) {
      return {
        'registered_vehicles': 0,
        'cars_in_lot': 0,
        'today_logs': 0,
        'total_users': 0,
      };
    }
  }

  Future<List<dynamic>> getAllLogs() async {
    try {
      final response = await _dio.get(
        '/history/get_all_logs',
        options: await _authOptions(),
      );
      return List<dynamic>.from(response.data as List);
    } catch (_) {
      return [];
    }
  }

  Future<List<dynamic>> getMembers() async {
    try {
      final response = await _dio.get(
        '/history/get_members',
        options: await _authOptions(),
      );
      return List<dynamic>.from(response.data as List);
    } catch (_) {
      return [];
    }
  }

  Future<List<dynamic>> getCustomers() async {
    try {
      final response = await _dio.get(
        '/history/get_customers',
        options: await _authOptions(),
      );
      return List<dynamic>.from(response.data as List);
    } catch (_) {
      return [];
    }
  }

  Future<List<dynamic>> getPlans() async {
    try {
      final response = await _dio.get('/sub/plans', options: await _authOptions());
      final payload = Map<String, dynamic>.from(response.data as Map);
      return List<dynamic>.from(payload['data'] ?? []);
    } catch (_) {
      return [];
    }
  }

  Future<bool> createPlan({
    required String planName,
    required int months,
    required double price,
    required String description,
  }) async {
    try {
      final response = await _dio.post(
        '/sub/plans',
        data: {
          'plan_name': planName,
          'months': months,
          'price': price,
          'description': description,
        },
        options: await _authOptions(),
      );
      return response.statusCode == 201 || response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>?> registerCustomer({
    required String fullName,
    required String phoneNumber,
    required String plateNumber,
    required String ownerName,
    required String password,
    required int planId,
  }) async {
    try {
      final response = await _dio.post(
        '/sub/register-customer',
        data: {
          'full_name': fullName,
          'phone_number': phoneNumber,
          'plate_number': plateNumber,
          'owner_name': ownerName,
          'password': password,
          'plan_id': planId,
        },
        options: await _authOptions(),
      );
      return Map<String, dynamic>.from(response.data as Map);
    } catch (_) {
      return null;
    }
  }

  Future<bool> forceOpen() async {
    try {
      final response = await _dio.post('/force-open', options: await _authOptions());
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  Future<bool> forceClose() async {
    try {
      final response = await _dio.post('/force-close', options: await _authOptions());
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }
}
