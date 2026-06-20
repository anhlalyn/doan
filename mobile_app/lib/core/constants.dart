import 'package:flutter/material.dart';

const String BASE_URL = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://172.20.10.4:5000/api',
);

class AppColors {
  static const Color primary = Color(0xFF173B70);
  static const Color secondary = Color(0xFF2461B5);
  // THÊM DÒNG NÀY: Đây là màu vàng mà SubPage đang tìm
  static const Color accent = Color(0xFFF2B705);
  static const Color background = Color(0xFFF1F5F9);
  static const Color card = Colors.white;
}
