class RegisteredVehicle {
  final String plateNumber;
  final String ownerName;
  final String expiryDate;

  RegisteredVehicle({
    required this.plateNumber, 
    required this.ownerName, 
    required this.expiryDate
  });

  factory RegisteredVehicle.fromJson(Map<String, dynamic> json) {
    return RegisteredVehicle(
      // Thêm '??' để gán giá trị mặc định nếu dữ liệu từ DB bị null
      plateNumber: json['plate_number'] ?? 'N/A',
      ownerName: json['owner_name'] ?? 'Chưa cập nhật',
      expiryDate: json['expiry_date'] ?? 'N/A',
    );
  }
}