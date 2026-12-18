<template>
  <div class="auth-container">
    <h1 class="title">Вход</h1>

    <form @submit.prevent="handleLogin" class="login-form">
      <p v-if="errorMessage" class="error-text" role="alert">
        {{ errorMessage }}
      </p>

      <label class="field-label">Логин</label>
      <input
        type="text"
        v-model="form.username"
        class="form-control"
        autocomplete="username"
        required
      />

      <label class="field-label">Пароль</label>
      <input
        type="password"
        v-model="form.password"
        class="form-control"
        autocomplete="current-password"
        required
      />

      <div class="back">
        <button type="button" class="link-btn" @click="$emit('switch-register')">
          Нет аккаунта? Зарегистрируйтесь, чтобы продолжить
        </button>
      </div>

      <button class="button submit-btn" type="submit" :disabled="submitting">
        {{ submitting ? 'Вход...' : 'Войти' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true,
  },
})

const emit = defineEmits(['authenticated', 'switch-register'])

const form = ref({
  username: '',
  password: '',
})
const submitting = ref(false)
const errorMessage = ref('')

function parseLoginError(status, data) {
  if (data && typeof data.error === 'string') {
    return data.field ? `Ошибка в поле «${data.field}»: ${data.error}` : data.error
  }
  if (data && typeof data.detail === 'string') {
    return data.detail
  }
  if (status === 400) return 'Проверьте правильность введённых данных (400).'
  if (status === 401) return 'Неверный логин или пароль (401).'
  if (status === 403) return 'Доступ запрещён проверкой безопасности (403).'
  return `Ошибка при входе (статус ${status}).`
}

const handleLogin = async () => {
  if (submitting.value) return
  errorMessage.value = ''
  submitting.value = true

  try {
    const res = await fetch(`${props.apiUrl}/auth/session`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({
        username: form.value.username.trim(),
        password: form.value.password,
      }),
    })

    let data = null
    try {
      data = await res.json()
    } catch {
      data = null
    }

    if (!res.ok) {
      errorMessage.value = parseLoginError(res.status, data)
      return
    }

    form.value.password = ''
    emit('authenticated', {
      user: data?.user || null,
      csrfToken: data?.csrf_token || '',
    })
  } catch {
    errorMessage.value = 'Не удалось подключиться к серверу'
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.title {
  margin-top: 24px;
  font-size: 46px;
  text-align: center;
  margin-bottom: 28px;
  color: #0f172a;
}

.login-form {
  display: flex;
  flex-direction: column;
  background: #ffffff;
  padding: 28px;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
}

.field-label {
  margin-bottom: 6px;
  font-weight: 600;
  color: #334155;
}

.back {
  text-align: center;
  margin-bottom: 18px;
}

.link-btn {
  background: none;
  border: none;
  padding: 0;
  color: #3b82f6;
  font-size: 14px;
  font-family: inherit;
  cursor: pointer;
}

.link-btn:hover {
  text-decoration: underline;
}

.submit-btn {
  display: block;
  margin: 8px auto 0;
  width: 100%;
  max-width: 260px;
}

.error-text {
  margin: 0 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  font-size: 14px;
}
</style>