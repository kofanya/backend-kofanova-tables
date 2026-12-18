<template>
  <section class="details-section">
    <div class="details-top">
      <button type="button" class="back-btn" @click="$emit('back')">
        ← Назад к списку столиков
      </button>
    </div>

    <p v-if="errorMessage" class="error-box" role="alert">
      {{ errorMessage }}
    </p>

    <p v-if="loadingTable" class="info-text">
      Загружаем информацию о столике...
    </p>

    <div v-else-if="table" class="table-summary">
      <span class="table-badge">Зона: {{ table.zone }}</span>
      <h2 class="table-title">Столик № {{ table.number }}</h2>
      <p class="table-capacity">Вместимость: {{ table.capacity }} чел.</p>
    </div>

    <div class="booking-card">
      <h3>Забронировать столик</h3>

      <p v-if="!canModify" class="info-box">
        Чтобы оформить бронь, войдите в аккаунт.
      </p>

      <p v-if="bookingSuccess" class="success-box" role="status">
        {{ bookingSuccess }}
      </p>

      <form @submit.prevent="handleCreateReservation" class="booking-form">
        <div class="booking-grid">
          <label class="field">
            <span>Имя гостя</span>
            <input
              type="text"
              v-model="bookingForm.guest_name"
              class="form-control"
              placeholder="Например, Иван"
              :disabled="!canModify || creatingBooking"
              required
            />
          </label>

          <label class="field">
            <span>Дата и время</span>
            <input
              type="datetime-local"
              v-model="bookingForm.date_time"
              class="form-control"
              :disabled="!canModify || creatingBooking"
              required
            />
          </label>

          <label class="field">
            <span>Количество гостей</span>
            <input
              type="number"
              v-model.number="bookingForm.guests_count"
              class="form-control"
              min="1"
              :disabled="!canModify || creatingBooking"
              required
            />
          </label>
        </div>

        <button
          type="submit"
          class="button booking-submit-btn"
          :disabled="!canModify || creatingBooking"
        >
          {{ creatingBooking ? "Сохранение..." : "Добавить бронь" }}
        </button>
      </form>
    </div>

    <div class="reservations-card">
      <h3>Брони столика</h3>

      <p v-if="loadingReservations" class="info-text">
        Загружаем список броней...
      </p>

      <p v-else-if="reservations.length === 0" class="empty-text">
        На этот столик пока нет броней.
      </p>

      <ul v-else class="reservations-list">
        <li v-for="item in reservations" :key="item.id" class="reservation-item">
          <div class="reservation-row">
            <div class="reservation-info">
              <div class="reservation-guest">Гость: {{ item.guest_name }}</div>
              <div class="reservation-meta">
                Время: {{ formatDateTime(item.date_time) }} · Гостей: {{ item.guests_count }} чел.
              </div>
            </div>

            <button
              v-if="isReservationOwner(item)"
              type="button"
              class="delete-btn"
              :disabled="deletingReservationId === item.id"
              @click="handleDeleteReservation(item.id)"
            >
              {{ deletingReservationId === item.id ? "Удаление..." : "Удалить" }}
            </button>
          </div>
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { ref, onMounted } from "vue";

const props = defineProps({
  apiUrl: {
    type: String,
    required: true,
  },
  tableId: {
    type: [Number, String],
    required: true,
  },
  csrfToken: {
    type: String,
    default: "",
  },
  canModify: {
    type: Boolean,
    default: false,
  },
  currentUser: {
    type: Object,
    default: null,
  },
});

defineEmits(["back"]);

const table = ref(null);
const reservations = ref([]);
const loadingTable = ref(false);
const loadingReservations = ref(false);
const creatingBooking = ref(false);
const deletingReservationId = ref(null);
const errorMessage = ref("");
const bookingSuccess = ref("");

const bookingForm = ref({
  guest_name: "",
  date_time: "",
  guests_count: 2,
});

function getCsrfToken() {
  if (props.csrfToken) return props.csrfToken;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("csrf_token="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

function isReservationOwner(reservation) {
  if (!props.canModify || !props.currentUser) return false;
  return (
    reservation.owner_id === props.currentUser.id ||
    props.currentUser.role === "admin"
  );
}

function parseApiError(status, data, fallbackText) {
  if (data && typeof data.error === "string") {
    return data.field ? `Ошибка в поле «${data.field}»: ${data.error}` : data.error;
  }
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (status === 400) return "Проверьте корректность введённых данных (400).";
  if (status === 401) return "Необходима авторизация (401).";
  if (status === 403) return "Недостаточно прав или ошибка проверки CSRF (403).";
  if (status === 404) return "Запись не найдена (404).";
  if (status === 409) return "Конфликт бронирования: превышена вместимость или время занято (409).";
  return fallbackText || `Ошибка сервера (статус ${status}).`;
}

function formatDateTime(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return String(value);
  }
  return parsed.toLocaleString("ru-RU", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

async function fetchTableDetails() {
  loadingTable.value = true;
  try {
    const res = await fetch(`${props.apiUrl}/api/tables/${props.tableId}`, {
      credentials: "include",
    });
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      errorMessage.value = parseApiError(res.status, data, "Не удалось загрузить столик.");
      table.value = null;
      return;
    }
    table.value = data;
  } catch {
    errorMessage.value = "Ошибка сети при загрузке столика.";
  } finally {
    loadingTable.value = false;
  }
}

async function fetchReservations() {
  loadingReservations.value = true;
  try {
    const res = await fetch(
      `${props.apiUrl}/api/tables/${props.tableId}/reservations`,
      { credentials: "include" }
    );
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      errorMessage.value = parseApiError(
        res.status,
        data,
        "Не удалось загрузить список броней."
      );
      reservations.value = [];
      return;
    }
    reservations.value = Array.isArray(data) ? data : [];
  } catch {
    errorMessage.value = "Ошибка сети при загрузке броней.";
  } finally {
    loadingReservations.value = false;
  }
}

async function handleCreateReservation() {
  if (creatingBooking.value) return;
  errorMessage.value = "";
  bookingSuccess.value = "";

  if (!props.canModify) {
    errorMessage.value = "Чтобы создать бронь, сначала войдите в аккаунт.";
    return;
  }

  creatingBooking.value = true;
  const csrf = getCsrfToken();

  try {
    const headers = {
      "Content-Type": "application/json",
    };
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }

    const res = await fetch(
      `${props.apiUrl}/api/tables/${props.tableId}/reservations`,
      {
        method: "POST",
        headers,
        credentials: "include",
        body: JSON.stringify({
          guest_name: bookingForm.value.guest_name.trim(),
          date_time: bookingForm.value.date_time,
          guests_count: Number(bookingForm.value.guests_count),
        }),
      }
    );

    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      errorMessage.value = parseApiError(res.status, data, "Не удалось создать бронь.");
      return;
    }

    bookingForm.value = { guest_name: "", date_time: "", guests_count: 2 };
    bookingSuccess.value = "Бронь добавлена.";
    await fetchReservations();
  } catch {
    errorMessage.value = "Ошибка сети при создании брони.";
  } finally {
    creatingBooking.value = false;
  }
}

async function handleDeleteReservation(reservationId) {
  errorMessage.value = "";
  bookingSuccess.value = "";

  if (!props.canModify) {
    errorMessage.value = "Чтобы удалить бронь, сначала войдите в аккаунт.";
    return;
  }

  deletingReservationId.value = reservationId;
  const csrf = getCsrfToken();

  try {
    const headers = {};
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }

    const res = await fetch(
      `${props.apiUrl}/api/reservations/${reservationId}`,
      {
        method: "DELETE",
        headers,
        credentials: "include",
      }
    );

    if (!res.ok) {
      let data = null;
      try {
        data = await res.json();
      } catch {
        data = null;
      }
      errorMessage.value = parseApiError(res.status, data, "Не удалось удалить бронь.");
      return;
    }

    reservations.value = reservations.value.filter((item) => item.id !== reservationId);
    bookingSuccess.value = "Бронь удалена.";
  } catch {
    errorMessage.value = "Ошибка сети при удалении брони.";
  } finally {
    deletingReservationId.value = null;
  }
}

onMounted(async () => {
  errorMessage.value = "";
  await Promise.all([fetchTableDetails(), fetchReservations()]);
});
</script>

<style scoped>
.details-section {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.details-top {
  display: flex;
  justify-content: flex-start;
}

.back-btn {
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #334155;
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  cursor: pointer;
}

.back-btn:hover {
  background: #f1f5f9;
}

.table-summary,
.booking-card,
.reservations-card {
  width: 100%;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  padding: 24px 28px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.04);
}

.table-summary {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.table-badge {
  font-size: 13px;
  font-weight: 600;
  color: #3b82f6;
  background: #eff6ff;
  padding: 4px 12px;
  border-radius: 999px;
}

.table-title {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  color: #0f172a;
}

.table-capacity {
  margin: 0;
  color: #64748b;
  font-size: 16px;
}

.booking-card h3,
.reservations-card h3 {
  margin: 0 0 16px;
  font-size: 19px;
  font-weight: 700;
  color: #0f172a;
}

.booking-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 8px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #334155;
}

.booking-submit-btn {
  display: block;
  margin: 8px auto 0;
  max-width: 260px;
}

.reservations-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reservation-item {
  padding: 16px 18px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

.reservation-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.reservation-guest {
  font-weight: 700;
  font-size: 16px;
  color: #0f172a;
  margin-bottom: 4px;
}

.reservation-meta {
  font-size: 14px;
  color: #64748b;
}

.delete-btn {
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  font-family: inherit;
  border-radius: 10px;
  cursor: pointer;
  color: #dc2626;
  background: #fff5f5;
  border: 1px solid #fecaca;
  transition: all 0.18s ease;
}

.delete-btn:hover:not(:disabled) {
  background: #fee2e2;
  border-color: #fca5a5;
}

.delete-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.info-text,
.empty-text {
  margin: 0;
  color: #64748b;
  text-align: center;
  padding: 12px 0;
}

.info-box {
  margin: 0 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
  font-size: 14px;
}

.error-box {
  margin: 0;
  padding: 12px 16px;
  border-radius: 12px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  font-size: 14px;
}

.success-box {
  margin: 0 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #15803d;
  font-size: 14px;
}

@media (max-width: 768px) {
  .booking-grid {
    grid-template-columns: 1fr;
  }

  .table-summary,
  .booking-card,
  .reservations-card {
    padding: 18px;
  }
}
</style>
