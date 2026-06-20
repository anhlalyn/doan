import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../core/constants.dart';

class AuthExpiredException implements Exception {
  const AuthExpiredException();

  @override
  String toString() => 'Phiên đăng nhập đã hết hạn';
}

class ApiService {
  final Dio send = Dio(
    BaseOptions(
      baseUrl: BASE_URL,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 10),
    ),
  );

  final FlutterSecureStorage storage = const FlutterSecureStorage();

  Future<Options> _getOptions() async {
    final token = await storage.read(key: 'access_token');

    return Options(
      headers: {
        'Authorization': 'Bearer ${token ?? ''}',
        'Content-Type': 'application/json',
      },
    );
  }

  Future<Options> authOptions() async {
    return _getOptions();
  }

  Future<Map<String, dynamic>?> addVehicle(
    String plateNumber,
    String ownerName,
  ) async {
    try {
      final options = await _getOptions();

      final response = await send.post(
        '/history/register-vehicle',
        data: {'plate_number': plateNumber, 'owner_name': ownerName},
        options: options,
      );

      if (response.statusCode == 201) {
        return Map<String, dynamic>.from(response.data as Map);
      }
      return null;
    } on DioException catch (e) {
      if (e.response?.statusCode == 401) {
        throw const AuthExpiredException();
      }
      rethrow;
    }
  }

  Future<List<dynamic>> getLogs() async {
    try {
      final options = await _getOptions();
      final response = await send.get('/history/my-logs', options: options);

      if (response.statusCode == 200) {
        return response.data['data'] ?? [];
      }
      return [];
    } on DioException catch (e) {
      if (e.response?.statusCode == 401) {
        throw const AuthExpiredException();
      }
      print('Lỗi API Get Logs: $e');
      return [];
    } catch (e) {
      print('Lỗi API Get Logs: $e');
      return [];
    }
  }

  Future<List<dynamic>> getMyVehicles(int customerId) async {
    try {
      final options = await _getOptions();
      final response = await send.get(
        '/history/my-vehicles/$customerId',
        options: options,
      );

      if (response.statusCode == 200) {
        return response.data['data'] ?? [];
      }
      return [];
    } on DioException catch (e) {
      if (e.response?.statusCode == 401) {
        throw const AuthExpiredException();
      }
      print('Lỗi API Get My Vehicles: $e');
      return [];
    } catch (e) {
      print('Lỗi API Get My Vehicles: $e');
      return [];
    }
  }
}
