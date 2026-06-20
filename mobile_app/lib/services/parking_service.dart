import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../core/constants.dart';
import '../models/vehicle_model.dart';

class ParkingService {
  // Khởi tạo Dio với cấu hình cơ bản
  final Dio _dio = Dio(
    BaseOptions(
      baseUrl: BASE_URL,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 10),
    ),
  );

  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  Future<List<Map<String, dynamic>>> fetchSubscriptionPlans() async {
    try {
      final response = await _dio.get('/sub/plans');

      if (response.statusCode == 200) {
        final List<dynamic> data = response.data['data'] ?? [];
        return data
            .map((plan) => Map<String, dynamic>.from(plan as Map))
            .where((plan) => plan['is_active'] != false)
            .toList();
      }
      return [];
    } on DioException catch (e) {
      print("Loi lay goi dang ky: ${e.message}");
      return [];
    } catch (e) {
      print("Loi khong xac dinh khi lay goi dang ky: $e");
      return [];
    }
  }

  Future<List<RegisteredVehicle>> fetchRegisteredVehicles(
    int customerId,
  ) async {
    try {
      // Nếu customerId = 0, lấy từ storage
      int id = customerId;
      if (id == 0) {
        String? customerIdStr = await _storage.read(key: 'customer_id');
        id = int.tryParse(customerIdStr ?? '0') ?? 0;

        if (id == 0) {
          print("❌ Không có customer_id! Người dùng chưa đăng nhập.");
          return [];
        }
      }

      print("📤 Lấy danh sách xe của customer_id: $id");

      final token = await _storage.read(key: 'access_token');
      if (token == null) {
        print("❌ Token không tồn tại!");
        return [];
      }

      final response = await _dio.get(
        '/history/my-vehicles/$id',
        options: Options(
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
          },
        ),
      );

      if (response.statusCode == 200) {
        // Ép kiểu dữ liệu từ JSON trả về
        final List<dynamic> data = response.data['data'] ?? [];
        print("✅ Đã lấy được ${data.length} xe");
        return data.map((v) => RegisteredVehicle.fromJson(v)).toList();
      }
      print("❌ API trả về status ${response.statusCode}");
      return [];
    } on DioException catch (e) {
      // Xử lý lỗi kết nối mạng (Timeout, 404, 500...)
      print("❌ Lỗi Dio: ${e.message}");
      print("   Response: ${e.response?.data}");
      return [];
    } catch (e) {
      print("❌ Lỗi không xác định: $e");
      return [];
    }
  }

  // Hàm xóa xe
  Future<bool> deleteVehicle(String plateNumber) async {
    try {
      // Lấy token từ storage
      String? token = await _storage.read(key: 'access_token');

      if (token == null) {
        print("❌ Token không tồn tại!");
        return false;
      }

      // Gọi API delete với token
      final response = await _dio.delete(
        '/history/delete-vehicle/$plateNumber',
        options: Options(
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
          },
        ),
      );

      if (response.statusCode == 200) {
        print("✅ Xóa xe thành công: $plateNumber");
        return true;
      }
      print("❌ Xóa xe thất bại: ${response.statusCode}");
      return false;
    } on DioException catch (e) {
      print("❌ Lỗi Dio khi xóa: ${e.message}");
      print("❌ Response: ${e.response?.data}");
      return false;
    } catch (e) {
      print("❌ Lỗi không xác định: $e");
      return false;
    }
  }

  // Hàm gia hạn xe
  Future<Map<String, dynamic>?> renewVehicle(
    String plateNumber,
    int months,
  ) async {
    try {
      String? token = await _storage.read(key: 'access_token');

      if (token == null) {
        print("❌ Token không tồn tại!");
        return null;
      }

      print("📤 Gia hạn xe: $plateNumber, $months tháng");

      final response = await _dio.post(
        '/history/renew-vehicle',
        data: {'plate_number': plateNumber, 'months': months},
        options: Options(
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
          },
        ),
      );

      if (response.statusCode == 200) {
        print("✅ Gia hạn xe thành công!");
        print("   Hết hạn mới: ${response.data['new_expiry_date']}");
        return response.data;
      }

      print("❌ Gia hạn xe thất bại: ${response.statusCode}");
      return null;
    } on DioException catch (e) {
      print("❌ Lỗi Dio khi gia hạn: ${e.message}");
      print("❌ Response: ${e.response?.data}");
      return null;
    } catch (e) {
      print("❌ Lỗi không xác định: $e");
      return null;
    }
  }
}
