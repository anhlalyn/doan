class UserProfile {
  final int customerId;
  final String fullName;
  final String phoneNumber;
  final String registeredPackage;
  final String? subscriptionExpiry;
  final int vehicleCount;

  const UserProfile({
    required this.customerId,
    required this.fullName,
    required this.phoneNumber,
    required this.registeredPackage,
    required this.subscriptionExpiry,
    required this.vehicleCount,
  });

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    return UserProfile(
      customerId: json['customer_id'] ?? 0,
      fullName: json['full_name']?.toString() ?? '',
      phoneNumber: json['phone_number']?.toString() ?? '',
      registeredPackage:
          json['registered_package']?.toString() ?? 'Chưa đăng ký gói',
      subscriptionExpiry: json['subscription_expiry']?.toString(),
      vehicleCount: json['vehicle_count'] ?? 0,
    );
  }
}
