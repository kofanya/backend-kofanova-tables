<script setup>
import { ref, onMounted } from "vue";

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
  currentUser: {
    type: Object,
    default: null,
  },
});

const emit = defineEmits(["error", "select-table"]);

const tables = ref([]);
const loading = ref(false);
const deletingId = ref(null);
const localError = ref("");
const editingId = ref(null);
const savingEdit = ref(false);
const editForm = ref({
  number: "",
  capacity: 1,
  zone: "",
});

function getCsrfToken() {
  if (props.csrfToken) return props.csrfToken;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("csrf_token="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

function isTableOwner(table) {
  if (!props.canModify || !props.currentUser) return false;
  return (
    table.owner_id === props.currentUser.id ||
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
  if (status === 400) return "Проверьте корректность заполненных полей (400).";
  if (status === 401) return "Необходима авторизация или срок сессии истёк (401).";
  if (status === 403) return "Недостаточно прав или ошибка проверки безопасности (403).";
  if (status === 404) return "Запись не найдена (404).";
  return fallbackText || `Ошибка сервера (статус ${status}).`;
}

function setError(message) {
  localError.value = message;
  emit("error", message);
}

async function fetchTables() {
  loading.value = true;
  setError("");

  try {
    const response = await fetch(`${props.apiUrl}/api/tables`, {
      credentials: "include",
    });
    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      setError(parseApiError(response.status, data, "Не удалось загрузить список столиков."));
      tables.value = [];
      return;
    }

    tables.value = Array.isArray(data) ? data : [];
  } catch {
    setError(
      "Не удалось подключиться к серверу API. Проверьте, что бэкенд запущен на http://localhost:8000."
    );
    tables.value = [];
  } finally {
    loading.value = false;
  }
}

function startEdit(table) {
  setError("");
  editingId.value = table.id;
  editForm.value = {
    number: table.number,
    capacity: table.capacity,
    zone: table.zone,
  };
}

function cancelEdit() {
  editingId.value = null;
}

async function handleSaveEdit(tableId) {
  setError("");

  if (!props.canModify) {
    setError("Чтобы редактировать столик, сначала войдите в аккаунт.");
    return;
  }

  savingEdit.value = true;
  const csrf = getCsrfToken();

  try {
    const headers = {
      "Content-Type": "application/json",
    };
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }

    const response = await fetch(`${props.apiUrl}/api/tables/${tableId}`, {
      method: "PATCH",
      headers,
      credentials: "include",
      body: JSON.stringify({
        number: editForm.value.number,
        capacity: Number(editForm.value.capacity),
        zone: editForm.value.zone,
      }),
    });

    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      setError(parseApiError(response.status, data, "Не удалось обновить столик."));
      return;
    }

    const idx = tables.value.findIndex((item) => item.id === tableId);
    if (idx !== -1 && data) {
      tables.value[idx] = data;
    }
    editingId.value = null;
  } catch {
    setError("Ошибка сети при обновлении столика.");
  } finally {
    savingEdit.value = false;
  }
}

async function handleDeleteTable(tableId) {
  setError("");

  if (!props.canModify) {
    setError("Чтобы удалить столик, сначала войдите в аккаунт.");
    return;
  }

  deletingId.value = tableId;
  const csrf = getCsrfToken();

  try {
    const headers = {};
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }

    const response = await fetch(`${props.apiUrl}/api/tables/${tableId}`, {
      method: "DELETE",
      headers,
      credentials: "include",
    });

    if (!response.ok) {
      let data = null;
      try {
        data = await response.json();
      } catch {
        data = null;
      }
      setError(parseApiError(response.status, data, "Не удалось удалить столик."));
      return;
    }

    if (editingId.value === tableId) {
      editingId.value = null;
    }
    tables.value = tables.value.filter((item) => item.id !== tableId);
  } catch {
    setError("Ошибка сети при удалении столика.");
  } finally {
    deletingId.value = null;
  }
}

onMounted(() => {
  fetchTables();
});
</script>

<template>
  <section class="tables-section">
    <div class="section-header">
      <h2>Список столиков</h2>
    </div>

    <p v-if="localError" class="error-box" role="alert">
      {{ localError }}
    </p>

    <p v-if="loading && tables.length === 0" class="info-text">
      Загружаем список столиков...
    </p>

    <p v-else-if="!loading && tables.length === 0" class="info-text">
      Список столиков пуст.
    </p>

    <ul v-else class="table-list">
      <li v-for="table in tables" :key="table.id" class="table-card">
        <form
          v-if="editingId === table.id"
          class="edit-form"
          @submit.prevent="handleSaveEdit(table.id)"
        >
          <div class="form-grid">
            <label class="field">
              <span>Номер столика</span>
              <input
                v-model="editForm.number"
                type="text"
                class="form-control"
                required
              />
            </label>
            <label class="field">
              <span>Вместимость</span>
              <input
                v-model.number="editForm.capacity"
                type="number"
                class="form-control"
                min="1"
                required
              />
            </label>
            <label class="field">
              <span>Зона</span>
              <input
                v-model="editForm.zone"
                type="text"
                class="form-control"
                required
              />
            </label>
          </div>

          <div class="card-actions">
            <button type="submit" class="save-btn" :disabled="savingEdit">
              {{ savingEdit ? "Сохранение..." : "Сохранить" }}
            </button>
            <button type="button" class="cancel-btn" @click="cancelEdit">
              Отмена
            </button>
          </div>
        </form>

        <template v-else>
          <div class="table-info">
            <span class="table-badge">Зона: {{ table.zone }}</span>
            <div class="table-number">Столик № {{ table.number }}</div>
            <div class="table-meta">Вместимость: {{ table.capacity }} чел.</div>
          </div>

          <div class="card-actions">
            <button
              type="button"
              class="details-btn"
              @click="$emit('select-table', table.id)"
            >
              Забронировать
            </button>

            <template v-if="isTableOwner(table)">
              <button
                type="button"
                class="edit-btn"
                @click="startEdit(table)"
              >
                Редактировать
              </button>
              <button
                type="button"
                class="delete-btn"
                :disabled="deletingId === table.id"
                @click="handleDeleteTable(table.id)"
              >
                {{ deletingId === table.id ? "Удаление..." : "Удалить" }}
              </button>
            </template>
          </div>
        </template>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.tables-section {
  width: 100%;
  max-width: 100%;
}

.section-header {
  margin-bottom: 24px;
  text-align: center;
}

.section-header h2 {
  margin: 0;
  font-size: 32px;
  font-weight: 700;
  color: #0f172a;
}

.form-grid {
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

.error-box {
  padding: 12px 16px;
  border: 1px solid #fecaca;
  background: #fef2f2;
  color: #b91c1c;
  border-radius: 12px;
  margin-bottom: 18px;
  font-size: 14px;
}

.info-text {
  color: #64748b;
  text-align: center;
  padding: 36px 0;
  font-size: 16px;
}

.table-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 100%;
}

.table-card {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 24px 28px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.04);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.table-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 26px rgba(15, 23, 42, 0.08);
}

.table-info {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.table-badge {
  font-size: 13px;
  font-weight: 600;
  color: #3b82f6;
  background: #eff6ff;
  padding: 4px 12px;
  border-radius: 999px;
}

.table-number {
  font-weight: 700;
  font-size: 22px;
  color: #0f172a;
}

.table-meta {
  color: #64748b;
  font-size: 15px;
}

.edit-form {
  width: 100%;
}

.card-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

.details-btn,
.edit-btn,
.save-btn,
.cancel-btn,
.delete-btn {
  padding: 9px 18px;
  font-size: 14px;
  font-weight: 600;
  font-family: inherit;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.18s ease;
}

.details-btn {
  color: #0f172a;
  background: #f8fafc;
  border: 1px solid #cbd5e1;
}

.details-btn:hover {
  background: #f1f5f9;
}

.edit-btn {
  color: #2563eb;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}

.edit-btn:hover {
  background: #dbeafe;
}

.save-btn {
  color: #ffffff;
  background: linear-gradient(135deg, #3b82f6 0%, #7c3aed 100%);
  border: none;
}

.save-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.cancel-btn {
  color: #475569;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
}

.cancel-btn:hover {
  background: #e2e8f0;
}

.delete-btn {
  color: #dc2626;
  background: #fff5f5;
  border: 1px solid #fecaca;
}

.delete-btn:hover:not(:disabled) {
  background: #fee2e2;
  border-color: #fca5a5;
}

.delete-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

@media (max-width: 768px) {
  .form-grid {
    grid-template-columns: 1fr;
  }

  .table-card {
    padding: 18px;
  }
}
</style>