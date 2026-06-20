const HISTORY_API = "/api/history";
const SUB_API = "/api/sub";
const PARKING_API = "/api";
const MAX_SLOT_COUNT = 2;
let cachedPlans = [];
let cachedCustomers = [];
let cachedRfidCards = [];
let rfidEnrollPollTimer = null;

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatType(type) {
  if (type === "MEMBER") return "Khách tháng";
  if (type === "GUEST") return "Vãng lai";
  return type || "Xe";
}

function formatStatus(status) {
  if (status === "ACTIVE") return "Còn hạn";
  if (status === "EXPIRING") return "Sắp hết hạn";
  if (status === "EXPIRED") return "Hết hạn";
  return status || "Không rõ";
}

function statusBadgeClass(status) {
  if (status === "ACTIVE") return "bg-success";
  if (status === "EXPIRING") return "bg-warning text-dark";
  return "bg-danger";
}

function formatMoney(value) {
  const amount = Number(value || 0);
  return `${amount.toLocaleString("vi-VN")} đ`;
}

function formatPaymentStatus(status) {
  if (status === "PAID") return "Đã thanh toán";
  if (status === "UNPAID") return "Chưa thanh toán";
  if (status === "PENDING") return "Đang chờ";
  if (status === "FAILED") return "Thất bại";
  return status || "Không rõ";
}

function paymentBadgeClass(status) {
  if (status === "PAID") return "bg-success";
  if (status === "UNPAID") return "bg-warning text-dark";
  if (status === "PENDING") return "bg-info text-dark";
  return "bg-secondary";
}

function showAlert(message, type = "success") {
  const alertBox = $("action-alert");
  if (!alertBox) return;
  alertBox.className = `alert alert-${type} mb-4`;
  alertBox.textContent = message;
  alertBox.classList.remove("d-none");
  window.clearTimeout(showAlert.timer);
  showAlert.timer = window.setTimeout(
    () => alertBox.classList.add("d-none"),
    5000,
  );
}

async function sendJson(url, method, payload) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(
      data.msg || data.message || "Khong thuc hien duoc thao tac",
    );
    error.status = res.status;
    error.data = data;
    throw error;
  }
  return data;
}

function toDateInputValue(value) {
  if (!value || value === "N/A") return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const parts = String(value).split("/");
  if (parts.length === 3) return `${parts[2]}-${parts[1]}-${parts[0]}`;
  return "";
}

function getModal(id) {
  const element = $(id);
  if (!element || !window.bootstrap) return null;
  return bootstrap.Modal.getOrCreateInstance(element);
}

function fillPlanOptions(selectId, selectedPlanId = "") {
  const select = $(selectId);
  if (!select) return;
  select.innerHTML =
    '<option value="">Không gán gói</option>' +
    cachedPlans
      .map(
        (plan) => `
        <option value="${plan.id}" ${Number(plan.id) === Number(selectedPlanId) ? "selected" : ""}>
            ${escapeHtml(plan.plan_name)} - ${plan.months} tháng - ${formatMoney(plan.price)}
        </option>
    `,
      )
      .join("");
}

function formatGuestFeePolicy(policy) {
  if (!policy) return "Chưa có bảng giá.";
  return `Miễn phí ${policy.grace_minutes} phút, giờ đầu ${formatMoney(policy.first_hour_fee)}, mỗi giờ tiếp theo ${formatMoney(policy.next_hour_fee)}.`;
}

function getGuestFeeFormPayload() {
  return {
    grace_minutes: Number($("fee-grace-minutes")?.value || 0),
    first_hour_fee: Number($("fee-first-hour")?.value || 0),
    next_hour_fee: Number($("fee-next-hour")?.value || 0),
  };
}

function renderGuestFeePreview(policy) {
  if ($("guest-fee-preview"))
    $("guest-fee-preview").innerText = formatGuestFeePolicy(policy);
}

function fillGuestFeeForm(policy) {
  if (!policy || !$("fee-grace-minutes")) return;
  $("fee-grace-minutes").value = policy.grace_minutes ?? 0;
  $("fee-first-hour").value = policy.first_hour_fee ?? 0;
  $("fee-next-hour").value = policy.next_hour_fee ?? 0;
  renderGuestFeePreview(policy);
}

function fillCameraSettingsForm(settings) {
  if (!settings || !$("camera-detection")) return;
  $("camera-detection").value = settings.camera_detection ?? "";
  $("camera-monitor").value = settings.camera_monitor ?? "";
}

async function updateStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();

    $("count-registered").innerText = data.registered_vehicles || 0;
    $("count-in-lot").innerText = `${data.cars_in_lot || 0}/${MAX_SLOT_COUNT}`;
    $("count-today").innerText = data.today_logs || 0;
    $("count-accounts").innerText = data.total_users || 0;
    $("count-guest-revenue").innerText = formatMoney(
      data.today_guest_revenue || 0,
    );
    if ($("guest-fee-policy"))
      $("guest-fee-policy").innerText = formatGuestFeePolicy(
        data.guest_fee_policy,
      );
    fillGuestFeeForm(data.guest_fee_policy);

    const statusEl = $("lot-status");
    if ((data.cars_in_lot || 0) >= MAX_SLOT_COUNT) {
      statusEl.innerText = "Bãi đã đầy";
      statusEl.className = "badge bg-danger";
    } else {
      statusEl.innerText = "Còn chỗ";
      statusEl.className = "badge bg-success";
    }
  } catch (error) {
    console.error("Lỗi thống kê:", error);
  }
}

async function loadLogs() {
  const tbody = $("log-body");
  if (!tbody) return;
  try {
    const res = await fetch(`${HISTORY_API}/get_all_logs`);
    const data = await res.json();

    if (!Array.isArray(data) || data.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="9" class="text-center text-muted">Đang chờ dữ liệu ra vào...</td></tr>';
    } else {
      tbody.innerHTML = data
        .map(
          (log) => `
                <tr>
                    <td class="small text-muted">${escapeHtml(log.entry_time || "---")}</td>
                    <td class="small text-muted">${escapeHtml(log.exit_time || "Đang trong bãi")}</td>
                    <td class="small">${escapeHtml(log.duration_text || "---")}</td>
                    <td class="fw-bold text-primary">${escapeHtml(log.plate_number || "---")}</td>
                    <td><span class="badge bg-info text-dark">${formatType(log.vehicle_type)}</span></td>
                    <td class="small">${escapeHtml(log.rfid_tag || "---")}</td>
                    <td class="small fw-semibold ${log.vehicle_type === "GUEST" ? "text-danger" : "text-success"}">
                        ${log.vehicle_type === "GUEST" ? formatMoney(log.parking_fee || 0) : "Gói tháng"}
                    </td>
                    <td><span class="badge ${paymentBadgeClass(log.payment_status)}">${formatPaymentStatus(log.payment_status)}</span></td>
                    <td>
                        ${log.image_url ? `<img src="${escapeHtml(log.image_url)}" class="img-preview shadow-sm" onclick="window.open(this.src, '_blank')" onerror="this.outerHTML='<span class=&quot;text-muted small&quot;>Không có ảnh</span>'">` : '<span class="text-muted small">Không có ảnh</span>'}
                    </td>
                </tr>
            `,
        )
        .join("");
    }

    if ($("ai-status")) {
      $("ai-status").innerText =
        `AI đang hoạt động ${new Date().toLocaleTimeString("vi-VN")}`;
      $("ai-status").className =
        "badge rounded-pill bg-success text-white px-3 py-2";
    }
  } catch (error) {
    if ($("ai-status")) {
      $("ai-status").innerText = "AI mất kết nối";
      $("ai-status").className =
        "badge rounded-pill bg-danger text-white px-3 py-2";
    }
  }
}

async function loadSlots() {
  const slotGrid = $("slot-grid");
  const slotSummary = $("slot-summary");
  if (!slotGrid || !slotSummary) return;
  try {
    const res = await fetch(`${PARKING_API}/parking-slots`);
    const payload = await res.json();
    const slots = payload.slots || [];

    slotSummary.innerText = `${payload.occupied_count || 0}/${payload.total_slots || 0} có xe`;

    if (!slots.length) {
      slotGrid.innerHTML =
        '<div class="col-12 text-muted small">Chưa có dữ liệu từ camera giám sát.</div>';
      return;
    }

    slotGrid.innerHTML = slots
      .map(
        (slot) => `
            <div class="col-4">
                <div class="border rounded-3 p-2 text-center ${slot.is_occupied ? "bg-danger-subtle border-danger" : "bg-success-subtle border-success"}">
                    <div class="fw-bold">Ô ${slot.slot_id}</div>
                    <div class="small ${slot.is_occupied ? "text-danger" : "text-success"}">${slot.is_occupied ? "Có xe" : "Trống"}</div>
                </div>
            </div>
        `,
      )
      .join("");
  } catch (error) {
    console.error("Lỗi tải ô đỗ:", error);
  }
}

async function loadMembers() {
  const container = $("member-list");
  if (!container) return;
  try {
    const res = await fetch(`${HISTORY_API}/get_members`);
    const data = await res.json();

    if (!Array.isArray(data) || data.length === 0) {
      container.innerHTML =
        '<div class="list-group-item text-muted">Chưa có khách đăng ký gói.</div>';
      return;
    }

    container.innerHTML = data
      .map(
        (member) => `
            <div class="list-group-item p-3 border-0 border-bottom bg-transparent">
                <div class="d-flex justify-content-between align-items-start gap-3">
                    <div>
                        <div class="fw-bold mb-1">${escapeHtml(member.owner_name || "Khách hàng")}</div>
                        <div class="text-primary fw-black fs-5 mb-1">${escapeHtml(member.plate_number || "---")}</div>
                        <div class="small text-muted mb-1"><i class="fas fa-phone me-1"></i>${escapeHtml(member.account_phone || "Chưa có tài khoản")}</div>
                        <div class="small text-muted mb-1"><i class="fas fa-layer-group me-1"></i>${escapeHtml(member.plan_name || "Chưa rõ gói")} - ${formatMoney(member.subscription_amount || 0)}</div>
                        <div class="small text-muted"><i class="far fa-calendar-alt me-1"></i>${escapeHtml(member.expiry_date_str || "---")}</div>
                    </div>
                    <div class="text-end">
                        <span class="badge ${statusBadgeClass(member.status)} shadow-sm mb-1">${formatStatus(member.status)}</span>
                        <div><span class="badge ${paymentBadgeClass(member.subscription_payment_status)}">${formatPaymentStatus(member.subscription_payment_status)}</span></div>
                    </div>
                </div>
            </div>
        `,
      )
      .join("");
  } catch (error) {
    console.error("Lỗi tải khách hàng:", error);
  }
}

async function loadCustomers() {
  const tbody = $("account-body");
  const summary = $("account-summary");
  if (!tbody || !summary) return;
  try {
    const res = await fetch(`${HISTORY_API}/get_customers`);
    const customers = await res.json();
    cachedCustomers = Array.isArray(customers) ? customers : [];

    if (!cachedCustomers.length) {
      summary.innerText = "0 tài khoản";
      tbody.innerHTML =
        '<tr><td colspan="7" class="text-center text-muted">Chưa có tài khoản nào.</td></tr>';
      return;
    }

    summary.innerText = `${cachedCustomers.length} tài khoản`;
    tbody.innerHTML = cachedCustomers
      .map((customer) => {
        const vehicles = customer.vehicles || [];
        const accountActions = `
                <div class="btn-group btn-group-sm">
                        <button class="btn btn-outline-primary" type="button" onclick="editAccount(${customer.id})"><i class="fas fa-edit"></i> Sửa</button>
                        <button class="btn btn-outline-danger" type="button" onclick="deleteAccount(${customer.id})"><i class="fas fa-trash"></i> Xóa</button>
                </div>
            `;
        if (!vehicles.length) {
          return `
                    <tr>
                        <td class="fw-semibold">${escapeHtml(customer.full_name || "Chưa cập nhật")}</td>
                        <td>${escapeHtml(customer.phone_number || "---")}</td>
                        <td colspan="4" class="text-muted">Chưa đăng ký xe hoặc gói tháng</td>
                        <td>${accountActions}</td>
                    </tr>
                `;
        }
        if (!vehicles.length) {
          return `
                    <tr>
                        <td class="fw-semibold">${escapeHtml(customer.full_name || "Chưa cập nhật")}</td>
                        <td>${escapeHtml(customer.phone_number || "---")}</td>
                        <td colspan="4" class="text-muted">Chưa đăng ký xe hoặc gói tháng</td>
                    </tr>
                `;
        }

        return vehicles
          .map(
            (vehicle, index) => `
                <tr class="${index > 0 ? "account-vehicle-row" : ""}">
                    <td>${index === 0 ? `<div class="fw-semibold">${escapeHtml(customer.full_name || "Chưa cập nhật")}</div><div class="small text-muted">${customer.is_admin ? "Quản trị" : "Khách hàng"}</div>` : ""}</td>
                    <td>${index === 0 ? escapeHtml(customer.phone_number || "---") : ""}</td>
                    <td>
                        <div class="fw-bold text-primary">${escapeHtml(vehicle.plate_number || "---")}</div>
                        <div class="small text-muted">${escapeHtml(vehicle.owner_name || "Chưa cập nhật")}</div>
                    </td>
                    <td>
                        <div class="fw-semibold">${escapeHtml(vehicle.plan_name || "Chưa rõ gói")}</div>
                        <div class="small text-muted">${formatMoney(vehicle.subscription_amount || 0)} - đăng ký ${escapeHtml(vehicle.last_subscription_at_str || "N/A")}</div>
                    </td>
                    <td><span class="badge ${paymentBadgeClass(vehicle.subscription_payment_status)}">${formatPaymentStatus(vehicle.subscription_payment_status)}</span></td>
                    <td>
                        <span class="badge ${statusBadgeClass(vehicle.status)}">${formatStatus(vehicle.status)}</span>
                        <div class="small text-muted mt-1">${escapeHtml(vehicle.expiry_date_str || "N/A")}</div>
                    </td>
                    <td>
                        <div class="btn-group btn-group-sm mb-1">
                            <button class="btn btn-outline-primary" type="button" onclick="editVehicle(${customer.id}, ${vehicle.id})"><i class="fas fa-car"></i> Sửa xe</button>
                            <button class="btn btn-outline-danger" type="button" onclick="deleteVehicleAdmin(${vehicle.id})"><i class="fas fa-trash"></i> Xóa xe</button>
                        </div>
                        ${index === 0 ? `<div>${accountActions}</div>` : ""}
                    </td>
                </tr>
            `,
          )
          .join("");
      })
      .join("");
  } catch (error) {
    console.error("Lỗi tải tài khoản:", error);
  }
}

async function loadPlans() {
  const select = $("plan-select");
  const list = $("plan-list");
  if (!select && !list) return;
  try {
    const res = await fetch(`${SUB_API}/plans`);
    const payload = await res.json();
    const plans = payload.data || [];
    cachedPlans = plans;

    if (!plans.length) {
      if (select)
        select.innerHTML = '<option value="">Chưa có gói nào</option>';
      if (list)
        list.innerHTML =
          '<div class="list-group-item text-muted">Chưa có gói nào.</div>';
      return;
    }

    if (select) {
      select.innerHTML =
        '<option value="">Chọn gói đăng ký</option>' +
        plans
          .map(
            (plan) => `
                <option value="${plan.id}">
                    ${escapeHtml(plan.plan_name)} - ${plan.months} tháng - ${formatMoney(plan.price)}
                </option>
            `,
          )
          .join("");
    }

    if (list) {
      list.innerHTML = plans
        .map(
          (plan) => `
                <div class="list-group-item p-3 plan-summary-item">
                    <div class="d-flex justify-content-between gap-3">
                        <div>
                            <div class="fw-bold">${escapeHtml(plan.plan_name)}</div>
                            <div class="small text-muted">${escapeHtml(plan.description || "Không có mô tả")}</div>
                        </div>
                        <span class="badge ${plan.is_active ? "bg-success" : "bg-secondary"} align-self-start">${plan.is_active ? "Đang mở" : "Tạm khóa"}</span>
                    </div>
                    <div class="d-flex justify-content-between mt-2 small">
                        <span><i class="far fa-calendar-alt me-1"></i>${plan.months} tháng</span>
                        <span class="fw-bold text-primary">${formatMoney(plan.price)}</span>
                    </div>
                    <div class="btn-group btn-group-sm mt-3">
                        <button class="btn btn-outline-primary" type="button" onclick="editPlan(${plan.id})"><i class="fas fa-edit"></i> Sửa</button>
                        <button class="btn btn-outline-danger" type="button" onclick="deletePlan(${plan.id})"><i class="fas fa-trash"></i> Xóa</button>
                    </div>
                </div>
            `,
        )
        .join("");
    }
  } catch (error) {
    console.error("Lỗi tải gói:", error);
  }
}

async function loadGuestFeeSettings() {
  if (!$("fee-grace-minutes")) return;
  try {
    const res = await fetch(`${PARKING_API}/guest-fee-settings`);
    const payload = await res.json();
    if (!res.ok) throw new Error(payload.msg || "Không tải được bảng giá");
    fillGuestFeeForm(payload.data);
  } catch (error) {
    console.error("Lỗi tải bảng giá:", error);
  }
}

async function loadCameraSettings() {
  if (!$("camera-detection")) return;
  try {
    const res = await fetch(`${PARKING_API}/camera-settings`);
    const payload = await res.json();
    if (!res.ok)
      throw new Error(payload.msg || "Không tải được cấu hình camera");
    fillCameraSettingsForm(payload.data);
  } catch (error) {
    console.error("Lỗi tải cấu hình camera:", error);
  }
}

async function loadRfidCards() {
  const tbody = $("rfid-card-body");
  const summary = $("rfid-card-summary");
  if (!tbody || !summary) return;

  try {
    const res = await fetch(`${PARKING_API}/rfid-cards`);
    const payload = await res.json();
    if (!res.ok)
      throw new Error(payload.msg || "Không tải được danh sách thẻ RFID");
    cachedRfidCards = payload.data || [];
    summary.innerText = `${cachedRfidCards.length} thẻ`;

    if (!cachedRfidCards.length) {
      tbody.innerHTML =
        '<tr><td colspan="5" class="text-center text-muted">Chưa có thẻ RFID nào.</td></tr>';
      return;
    }

    tbody.innerHTML = cachedRfidCards
      .map(
        (card) => `
            <tr>
                <td class="fw-bold text-primary">${escapeHtml(card.rfid_tag || "---")}</td>
                <td>${escapeHtml(card.owner_name || "---")}</td>
                <td><span class="badge ${card.is_active ? "bg-success" : "bg-secondary"}">${card.is_active ? "Đang dùng" : "Tạm khóa"}</span></td>
                <td class="small text-muted">${card.created_at ? new Date(card.created_at).toLocaleString("vi-VN") : "---"}</td>
                <td class="text-end">
                    <div class="btn-group btn-group-sm">
                        <button class="btn btn-outline-primary" type="button" onclick="editRfidCard(${card.id})"><i class="fas fa-edit"></i> Sửa</button>
                        <button class="btn btn-outline-danger" type="button" onclick="deleteRfidCard(${card.id})"><i class="fas fa-trash"></i> Xóa</button>
                    </div>
                </td>
            </tr>
        `,
      )
      .join("");
  } catch (error) {
    tbody.innerHTML =
      '<tr><td colspan="5" class="text-center text-danger">Không tải được danh sách thẻ RFID.</td></tr>';
    console.error("Lỗi tải RFID:", error);
  }
}

async function handleCreatePlan(event) {
  event.preventDefault();

  const payload = {
    plan_name: $("plan-name").value.trim(),
    months: Number($("plan-months").value),
    price: Number($("plan-price").value || 0),
    description: $("plan-description").value.trim(),
    is_active: $("plan-active") ? $("plan-active").checked : true,
  };

  const res = await fetch(`${SUB_API}/plans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  if (!res.ok) {
    showAlert(data.msg || "Không tạo được gói đăng ký", "danger");
    return;
  }

  $("plan-form").reset();
  showAlert("Đã tạo gói đăng ký mới.", "success");
  await loadPlans();
}

async function handleRegisterCustomer(event) {
  event.preventDefault();

  const payload = {
    full_name: $("customer-name").value.trim(),
    phone_number: $("customer-phone").value.trim(),
    plate_number: $("customer-plate").value.trim(),
    owner_name: $("customer-owner").value.trim(),
    password: $("customer-password").value.trim(),
    plan_id: Number($("plan-select").value),
  };

  const res = await fetch(`${SUB_API}/register-customer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  if (!res.ok) {
    showAlert(data.msg || "Không đăng ký được cho khách hàng", "danger");
    return;
  }

  $("customer-subscription-form").reset();
  await Promise.all([loadMembers(), loadCustomers(), updateStats()]);

  const passwordNotice = data.default_password
    ? ` Mật khẩu mặc định: ${data.default_password}.`
    : "";
  showAlert(
    `Đã đăng ký ${data.plan_name} cho xe ${data.plate_number}, hết hạn ${data.expiry_date}.${passwordNotice}`,
    "success",
  );
}

async function handleGuestFeeSubmit(event) {
  event.preventDefault();

  const payload = getGuestFeeFormPayload();
  const res = await fetch(`${PARKING_API}/guest-fee-settings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  if (!res.ok) {
    showAlert(data.msg || "Không lưu được bảng giá", "danger");
    return;
  }

  fillGuestFeeForm(data.data);
  if ($("guest-fee-policy"))
    $("guest-fee-policy").innerText = formatGuestFeePolicy(data.data);
  showAlert("Đã cập nhật bảng giá khách vãng lai.", "success");
}

async function handleCameraSettingsSubmit(event) {
  event.preventDefault();

  const payload = {
    camera_detection: $("camera-detection").value.trim(),
    camera_monitor: $("camera-monitor").value.trim(),
  };

  try {
    const data = await sendJson(
      `${PARKING_API}/camera-settings`,
      "POST",
      payload,
    );
    fillCameraSettingsForm(data.data);
    showAlert(data.msg || "Đã cập nhật cấu hình camera.", "success");
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

function resetRfidCardForm() {
  $("rfid-card-form")?.reset();
  if ($("rfid-card-id")) $("rfid-card-id").value = "";
  if ($("rfid-card-active")) $("rfid-card-active").checked = true;
  if ($("rfid-card-submit")) $("rfid-card-submit").innerText = "Lưu";
  $("rfid-card-cancel")?.classList.add("d-none");
}

async function handleRfidCardSubmit(event) {
  event.preventDefault();

  const cardId = $("rfid-card-id")?.value;
  const payload = {
    rfid_tag: $("rfid-card-tag").value.trim().toUpperCase(),
    owner_name: $("rfid-card-owner").value.trim(),
    is_active: $("rfid-card-active").checked,
  };

  try {
    if (cardId) {
      await sendJson(`${PARKING_API}/rfid-cards/${cardId}`, "PUT", payload);
      showAlert("Đã cập nhật thẻ RFID.", "success");
    } else {
      await sendJson(`${PARKING_API}/rfid-cards`, "POST", payload);
      showAlert("Đã thêm thẻ RFID mới.", "success");
    }
    resetRfidCardForm();
    await loadRfidCards();
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

function setRfidEnrollStatus(message, type = "info") {
  const statusBox = $("rfid-enroll-status");
  if (!statusBox) return;
  statusBox.className = `alert alert-${type} mb-4`;
  statusBox.textContent = message;
}

function setRfidPendingStatus(message) {
  const statusBox = $("rfid-enroll-status");
  if (!statusBox) return;
  statusBox.className =
    "alert alert-warning mb-4 d-flex flex-wrap align-items-center justify-content-between gap-2";
  statusBox.innerHTML = `
    <span>${escapeHtml(message)}</span>
    <button id="rfid-clear-pending" class="btn btn-sm btn-outline-dark" type="button">
      Huy phien cho xe
    </button>
  `;
  $("rfid-clear-pending")?.addEventListener("click", clearPendingRfidSession);
}

async function clearPendingRfidSession() {
  try {
    await sendJson(`${PARKING_API}/rfid_status`, "DELETE");
    setRfidEnrollStatus("Da huy phien xe dang cho quet the. Bam them the lai.", "success");
    showAlert("Da huy phien cho RFID.", "success");
    if ($("rfid-card-submit")) $("rfid-card-submit").disabled = false;
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

async function pollRfidEnrollment() {
  try {
    const res = await fetch(`${PARKING_API}/rfid-cards/enroll-status`);
    const payload = await res.json();
    const data = payload.data || {};

    if (payload.status === "waiting") {
      setRfidEnrollStatus("Đang chờ quét thẻ RFID mới...", "info");
      return;
    }

    if (rfidEnrollPollTimer) {
      window.clearInterval(rfidEnrollPollTimer);
      rfidEnrollPollTimer = null;
    }

    if (payload.status === "done") {
      setRfidEnrollStatus(
        `Đã thêm thẻ RFID ${data.rfid_tag || ""}.`,
        "success",
      );
      await loadRfidCards();
      showAlert("Đã thêm thẻ RFID mới.", "success");
      if ($("rfid-card-submit")) $("rfid-card-submit").disabled = false;
      window.setTimeout(resetRfidCardForm, 1200);
      return;
    }

    if (payload.status === "error" || payload.status === "expired") {
      setRfidEnrollStatus(data.msg || "Không thể thêm thẻ RFID.", "danger");
      if ($("rfid-card-submit")) $("rfid-card-submit").disabled = false;
    }
  } catch (error) {
    setRfidEnrollStatus("ất kết nối khi chờ quét thẻ RFID.", "danger");
  }
}

async function handleRfidCardScanSubmit(event) {
  event.preventDefault();

  const cardId = $("rfid-card-id")?.value;
  const payload = {
    rfid_tag: $("rfid-card-tag").value.trim().toUpperCase(),
    owner_name: $("rfid-card-owner").value.trim(),
    is_active: $("rfid-card-active").checked,
  };

  try {
    if (cardId) {
      await sendJson(`${PARKING_API}/rfid-cards/${cardId}`, "PUT", payload);
      showAlert("Đã cập nhật thẻ RFID.", "success");
      resetRfidCardForm();
      await loadRfidCards();
      return;
    }

    if ($("rfid-card-submit")) $("rfid-card-submit").disabled = true;
    $("rfid-card-cancel")?.classList.remove("d-none");
    await sendJson(`${PARKING_API}/rfid-cards/enroll`, "POST", {
      owner_name: payload.owner_name,
      is_active: payload.is_active,
    });
    setRfidEnrollStatus("Vui lòng quét thẻ RFID mới trên đầu đọc.", "info");
    if (rfidEnrollPollTimer) window.clearInterval(rfidEnrollPollTimer);
    rfidEnrollPollTimer = window.setInterval(pollRfidEnrollment, 1000);
  } catch (error) {
    if ($("rfid-card-submit")) $("rfid-card-submit").disabled = false;
    if (error.status === 409) {
      setRfidPendingStatus(
        error.message || "Dang co xe cho quet the, can xu ly hoac huy phien cho truoc.",
      );
      return;
    }
    showAlert(error.message, "danger");
  }
}

async function cancelRfidEnrollment() {
  if (rfidEnrollPollTimer) {
    window.clearInterval(rfidEnrollPollTimer);
    rfidEnrollPollTimer = null;
  }
  try {
    await sendJson(`${PARKING_API}/rfid-cards/enroll`, "DELETE");
  } catch (error) {
    console.warn("Không thể hủy phiên quét RFID:", error);
  }
  resetRfidCardForm();
  if ($("rfid-card-submit"))
    $("rfid-card-submit").innerText = "Thêm thẻ khách hàng";
}

function resetRfidCardForm() {
  if (rfidEnrollPollTimer) {
    window.clearInterval(rfidEnrollPollTimer);
    rfidEnrollPollTimer = null;
  }
  const statusBox = $("rfid-enroll-status");
  if (statusBox) statusBox.classList.add("d-none");
  $("rfid-card-form")?.reset();
  if ($("rfid-card-id")) $("rfid-card-id").value = "";
  if ($("rfid-card-tag")) $("rfid-card-tag").value = "";
  if ($("rfid-card-active")) $("rfid-card-active").checked = true;
  if ($("rfid-card-submit")) {
    $("rfid-card-submit").innerText = "Thêm thẻ khách hàng";
    $("rfid-card-submit").disabled = false;
  }
  $("rfid-card-cancel")?.classList.add("d-none");
}

function resetPlanForm() {
  $("plan-form")?.reset();
  if ($("plan-id")) $("plan-id").value = "";
  if ($("plan-active")) $("plan-active").checked = true;
  $("plan-cancel-edit")?.classList.add("d-none");
}

window.editPlan = function editPlan(planId) {
  const plan = cachedPlans.find((item) => Number(item.id) === Number(planId));
  if (!plan) return;
  $("edit-plan-id").value = plan.id;
  $("edit-plan-name").value = plan.plan_name || "";
  $("edit-plan-months").value = plan.months || 1;
  $("edit-plan-price").value = plan.price || 0;
  $("edit-plan-description").value = plan.description || "";
  $("edit-plan-active").checked = Boolean(plan.is_active);
  getModal("edit-plan-modal")?.show();
};

window.deletePlan = function deletePlan(planId) {
  if (!confirm("Xóa gói này? Gói đang được sử dụng sẽ được tạm khóa.")) return;
  sendJson(`${SUB_API}/plans/${planId}`, "DELETE")
    .then(async (data) => {
      showAlert(data.msg || "Đã xóa gói.", "success");
      await loadPlans();
    })
    .catch((error) => showAlert(error.message, "danger"));
};

function resetAccountForm() {
  $("account-form")?.reset();
  if ($("account-id")) $("account-id").value = "";
  if ($("account-submit")) $("account-submit").innerText = "Lưu";
  $("account-cancel-edit")?.classList.add("d-none");
}

async function handleAccountSubmit(event) {
  event.preventDefault();
  const accountId = $("account-id")?.value;
  const payload = {
    full_name: $("account-name").value.trim(),
    phone_number: $("account-phone-input").value.trim(),
    password: $("account-password").value.trim(),
    is_admin: $("account-admin").checked,
  };

  try {
    if (accountId) {
      await sendJson(`${HISTORY_API}/customers/${accountId}`, "PUT", payload);
      showAlert("Đã cập nhật tài khoản.", "success");
    } else {
      const data = await sendJson(`${HISTORY_API}/customers`, "POST", payload);
      const passwordNotice = data.default_password
        ? ` Mật khẩu: ${data.default_password}.`
        : "";
      showAlert(`Đã tạo tài khoản.${passwordNotice}`, "success");
    }
    resetAccountForm();
    await Promise.all([loadCustomers(), updateStats()]);
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

window.editAccount = function editAccount(customerId) {
  const customer = cachedCustomers.find(
    (item) => Number(item.id) === Number(customerId),
  );
  if (!customer) return;
  $("account-id").value = customer.id;
  $("account-name").value = customer.full_name || "";
  $("account-phone-input").value = customer.phone_number || "";
  $("account-password").value = "";
  $("account-admin").checked = Boolean(customer.is_admin);
  $("account-submit").innerText = "Cập nhật";
  $("account-cancel-edit")?.classList.remove("d-none");
  $("account-name")?.focus();
};

window.deleteAccount = function deleteAccount(customerId) {
  if (!confirm("Xóa tài khoản này và các xe đăng ký của tài khoản?")) return;
  sendJson(`${HISTORY_API}/customers/${customerId}`, "DELETE")
    .then(async () => {
      showAlert("Đã xóa tài khoản.", "success");
      resetAccountForm();
      await Promise.all([loadCustomers(), loadMembers(), updateStats()]);
    })
    .catch((error) => showAlert(error.message, "danger"));
};

window.editVehicle = function editVehicle(customerId, vehicleId) {
  const customer = cachedCustomers.find(
    (item) => Number(item.id) === Number(customerId),
  );
  const vehicle = customer?.vehicles?.find(
    (item) => Number(item.id) === Number(vehicleId),
  );
  if (!vehicle) return;

  fillPlanOptions("edit-vehicle-plan", vehicle.plan_id || "");
  $("edit-vehicle-id").value = vehicle.id;
  $("edit-vehicle-plate").value = vehicle.plate_number || "";
  $("edit-vehicle-owner").value = vehicle.owner_name || "";
  $("edit-vehicle-expiry").value =
    toDateInputValue(vehicle.expiry_date) ||
    toDateInputValue(vehicle.expiry_date_str);
  getModal("edit-vehicle-modal")?.show();
};

window.deleteVehicleAdmin = function deleteVehicleAdmin(vehicleId) {
  if (!confirm("Xóa xe đăng ký này?")) return;
  sendJson(`${HISTORY_API}/registered-vehicles/${vehicleId}`, "DELETE")
    .then(async () => {
      showAlert("Đã xóa xe.", "success");
      await Promise.all([loadCustomers(), loadMembers(), updateStats()]);
    })
    .catch((error) => showAlert(error.message, "danger"));
};

window.editRfidCard = function editRfidCard(cardId) {
  const card = cachedRfidCards.find(
    (item) => Number(item.id) === Number(cardId),
  );
  if (!card) return;
  $("rfid-card-id").value = card.id;
  $("rfid-card-tag").value = card.rfid_tag || "";
  $("rfid-card-owner").value = card.owner_name || "";
  $("rfid-card-active").checked = Boolean(card.is_active);
  $("rfid-card-submit").innerText = "Cập nhật";
  $("rfid-card-cancel")?.classList.remove("d-none");
  $("rfid-card-owner")?.focus();
};

window.deleteRfidCard = function deleteRfidCard(cardId) {
  if (!confirm("Xóa thẻ RFID này?")) return;
  sendJson(`${PARKING_API}/rfid-cards/${cardId}`, "DELETE")
    .then(async () => {
      showAlert("Đã xóa thẻ RFID.", "success");
      resetRfidCardForm();
      await loadRfidCards();
    })
    .catch((error) => showAlert(error.message, "danger"));
};

async function handleEditPlanSubmit(event) {
  event.preventDefault();
  const planId = $("edit-plan-id").value;
  const payload = {
    plan_name: $("edit-plan-name").value.trim(),
    months: Number($("edit-plan-months").value),
    price: Number($("edit-plan-price").value || 0),
    description: $("edit-plan-description").value.trim(),
    is_active: $("edit-plan-active").checked,
  };

  try {
    await sendJson(`${SUB_API}/plans/${planId}`, "PUT", payload);
    getModal("edit-plan-modal")?.hide();
    showAlert("Đã cập nhật gói đăng ký.", "success");
    await loadPlans();
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

async function handleEditVehicleSubmit(event) {
  event.preventDefault();
  const vehicleId = $("edit-vehicle-id").value;
  const planId = $("edit-vehicle-plan").value;
  const payload = {
    plate_number: $("edit-vehicle-plate").value.trim(),
    owner_name: $("edit-vehicle-owner").value.trim(),
    expiry_date: $("edit-vehicle-expiry").value,
    plan_id: planId ? Number(planId) : null,
  };

  try {
    await sendJson(
      `${HISTORY_API}/registered-vehicles/${vehicleId}`,
      "PUT",
      payload,
    );
    getModal("edit-vehicle-modal")?.hide();
    showAlert("Đã cập nhật xe đăng ký.", "success");
    await Promise.all([loadCustomers(), loadMembers(), updateStats()]);
  } catch (error) {
    showAlert(error.message, "danger");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if ($("rfid-card-submit"))
    $("rfid-card-submit").innerText = "Thêm thẻ khách hàng";
  $("plan-form")?.addEventListener("submit", handleCreatePlan);
  $("plan-cancel-edit")?.addEventListener("click", resetPlanForm);
  $("account-form")?.addEventListener("submit", handleAccountSubmit);
  $("account-cancel-edit")?.addEventListener("click", resetAccountForm);
  $("edit-plan-form")?.addEventListener("submit", handleEditPlanSubmit);
  $("edit-vehicle-form")?.addEventListener("submit", handleEditVehicleSubmit);
  $("customer-subscription-form")?.addEventListener(
    "submit",
    handleRegisterCustomer,
  );
  $("guest-fee-form")?.addEventListener("submit", handleGuestFeeSubmit);
  $("camera-settings-form")?.addEventListener(
    "submit",
    handleCameraSettingsSubmit,
  );
  $("rfid-card-form")?.addEventListener("submit", handleRfidCardScanSubmit);
  $("rfid-card-cancel")?.addEventListener("click", cancelRfidEnrollment);
  $("fee-grace-minutes")?.addEventListener("input", () =>
    renderGuestFeePreview(getGuestFeeFormPayload()),
  );
  $("fee-first-hour")?.addEventListener("input", () =>
    renderGuestFeePreview(getGuestFeeFormPayload()),
  );
  $("fee-next-hour")?.addEventListener("input", () =>
    renderGuestFeePreview(getGuestFeeFormPayload()),
  );

  updateStats();
  loadLogs();
  loadSlots();
  loadMembers();
  loadCustomers();
  loadPlans();
  loadGuestFeeSettings();
  loadCameraSettings();
  loadRfidCards();

  setInterval(updateStats, 5000);
  setInterval(loadLogs, 2000);
  setInterval(loadSlots, 1000);
  setInterval(loadMembers, 10000);
  setInterval(loadCustomers, 10000);
  setInterval(loadPlans, 15000);
  setInterval(loadRfidCards, 15000);
});
