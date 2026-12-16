<script setup>
import { ref, computed, onMounted } from "vue";
import AppHeader from "./components/AppHeader.vue";
import LoginPage from "./components/LoginPage.vue";
import RegisterPage from "./components/RegisterPage.vue";
import TableList from "./components/TableList.vue";
import CreateTablePage from "./components/CreateTablePage.vue";
import TableDetailsPage from "./components/TableDetailsPage.vue";

const API_URL = import.meta.env.VITE_API_URL ?? "";
const isAdmin = computed(() => currentUser.value?.role === "admin");
const activeView = ref("tables");
const selectedTableId = ref(null);
const errorMessage = ref("");
const currentUser = ref(null);
const csrfToken = ref("");

const isAuthenticated = computed(() => Boolean(currentUser.value));

function readCsrfCookie() {
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("csrf_token="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

async function fetchCurrentUser() {
  try {
    const response = await fetch(`${API_URL}/auth/me`, {
      credentials: "include",
    });
    if (!response.ok) {
      currentUser.value = null;
      return;
    }
    currentUser.value = await response.json();
    if (!csrfToken.value) {
      csrfToken.value = readCsrfCookie();
    }
  } catch {
    currentUser.value = null;
  }
}

async function handleAuthenticated({ user, csrfToken: newCsrfToken }) {
  errorMessage.value = "";
  csrfToken.value = newCsrfToken || readCsrfCookie();

  if (user) {
    currentUser.value = user;
  } else {
    await fetchCurrentUser();
  }

  activeView.value = "tables";
}

async function handleLogout() {
  errorMessage.value = "";
  const activeCsrf = csrfToken.value || readCsrfCookie();

  try {
    await fetch(`${API_URL}/auth/logout`, {
      method: "POST",
      credentials: "include",
      headers: activeCsrf ? { "X-CSRF-Token": activeCsrf } : {},
    });
  } catch {

  }

  currentUser.value = null;
  csrfToken.value = "";
  selectedTableId.value = null;
  activeView.value = "tables";
}

function handleSelectTable(tableId) {
  errorMessage.value = "";
  selectedTableId.value = tableId;
  activeView.value = "details";
}

onMounted(() => {
  fetchCurrentUser();
});
</script>

<template>
  <div class="app-shell">
    <AppHeader
      :active-view="activeView"
      :current-user="currentUser"
      :is-admin="isAdmin"
      @navigate="activeView = $event"
      @logout="handleLogout"
    />

    <p v-if="errorMessage" class="global-error" role="alert">
      {{ errorMessage }}
    </p>

    <LoginPage
      v-if="activeView === 'login'"
      :api-url="API_URL"
      @authenticated="handleAuthenticated"
      @switch-register="activeView = 'register'"
    />

    <RegisterPage
      v-else-if="activeView === 'register'"
      :api-url="API_URL"
      @switch-login="activeView = 'login'"
    />

    <main v-else class="container">
      <CreateTablePage
        v-if="activeView === 'create-table'"
        :api-url="API_URL"
        :csrf-token="csrfToken"
        :can-modify="isAdmin"
        @created="activeView = 'tables'"
        @back="activeView = 'tables'"
      />

      <TableDetailsPage
        v-else-if="activeView === 'details' && selectedTableId !== null"
        :api-url="API_URL"
        :table-id="selectedTableId"
        :csrf-token="csrfToken"
        :can-modify="isAuthenticated"
        :current-user="currentUser"
        @back="activeView = 'tables'"
      />

      <TableList
        v-else
        :api-url="API_URL"
        :csrf-token="csrfToken"
        :can-modify="isAdmin"
        :current-user="currentUser"
        @error="errorMessage = $event"
        @select-table="handleSelectTable"
      />
    </main>
  </div>
</template>

<style scoped>
.global-error {
  max-width: 1250px;
  margin: 88px auto 0;
  padding: 12px 16px;
  border-radius: 12px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
}

.global-error + .auth-container,
.global-error + .container {
  margin-top: 20px;
}
</style>