<template>
  <div class="auth-container">
    <h1 class="title">Новый столик</h1>

    <form @submit.prevent="handleCreate" class="create-form">
      <div class="top-row">
        <span class="subtitle">Заполните параметры столика</span>
        <button type="button" class="back-btn" @click="$emit('back')">
          ← К списку
        </button>
      </div>

      <p v-if="!canModify" class="info-box">
        Чтобы создать столик, войдите в аккаунт через раздел «Вход».
      </p>

      <p v-if="errorMessage" class="error-box" role="alert">
        {{ errorMessage }}
      </p>

      <p v-if="successMessage" class="success-box" role="status">
        {{ successMessage }}
      </p>

      <label class="field-label">Номер столика</label>
      <input
        type="text"
        v-model="form.number"
        class="form-control"
        placeholder="Например, 1A"
        :disabled="!canModify || submitting"
        required
      />

      <label class="field-label">Вместимость (чел.)</label>
      <input
        type="number"
        v-model.number="form.capacity"
        class="form-control"
        min="1"
        :disabled="!canModify || submitting"
        required
      />

      <label class="field-label">Зона</label>
      <input
        type="text"
        v-model="form.zone"
        class="form-control"
        placeholder="Например, Окно"
        :disabled="!canModify || submitting"
        required
      />

      <button
        type="submit"
        class="button submit-btn"
        :disabled="!canModify || submitting"
      >
        {{ submitting ? "Создание..." : "Создать столик" }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref } from "vue";

const props = defineProps({
  apiUrl: {
    type: String,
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
});

const emit = defineEmits(["created", "back"]);

const form = ref({
  number: "",
  capacity: 4,
  zone: "",
});
const submitting = ref(false);
const errorMessage = ref("");
const successMessage = ref("");

function getCsrfToken() {
  if (props.csrfToken) return props.csrfToken;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("csrf_token="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

function parseApiError(status, data) {
  if (data && typeof data.error === "string") {
    return data.field ? `Ошибка в поле «${data.field}»: ${data.error}` : data.error;
  }
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (status === 400) return "Проверьте корректность заполненных полей (400).";
  if (status === 401) return "Необходима авторизация (401).";
  if (status === 403) return "Недостаточно прав или ошибка проверки CSRF (403).";
  return `Ошибка при создании столика (статус ${status}).`;
}

const handleCreate = async () => {
  if (submitting.value) return;
  errorMessage.value = "";
  successMessage.value = "";

  if (!props.canModify) {
    errorMessage.value = "Чтобы создать столик, сначала войдите в аккаунт.";
    return;
  }

  submitting.value = true;
  const csrf = getCsrfToken();

  try {
    const headers = {
      "Content-Type": "application/json",
    };
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }

    const res = await fetch(`${props.apiUrl}/api/tables`, {
      method: "POST",
      headers,
      credentials: "include",
      body: JSON.stringify({
        number: form.value.number.trim(),
        capacity: Number(form.value.capacity),
        zone: form.value.zone.trim(),
      }),
    });

    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }

    if (!res.ok) {
      errorMessage.value = parseApiError(res.status, data);
      return;
    }

    form.value = { number: "", capacity: 4, zone: "" };
    successMessage.value = "Столик успешно создан.";
    emit("created", data);
  } catch {
    errorMessage.value = "Не удалось подключиться к серверу API.";
  } finally {
    submitting.value = false;
  }
};
</script>

<style scoped>
.title {
  margin-top: 20px;
  font-size: 42px;
  text-align: center;
  margin-bottom: 24px;
  color: #0f172a;
}

.create-form {
  display: flex;
  flex-direction: column;
  background: #ffffff;
  padding: 28px;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
}

.top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
}

.subtitle {
  font-size: 14px;
  color: #64748b;
}

.back-btn {
  padding: 6px 12px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  cursor: pointer;
}

.back-btn:hover {
  background: #f1f5f9;
}

.field-label {
  margin-bottom: 6px;
  font-weight: 600;
  color: #334155;
}

.submit-btn {
  display: block;
  margin: 10px auto 0;
  width: 100%;
  max-width: 260px;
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
  margin: 0 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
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
</style>