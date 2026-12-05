<template>
  <div class="auth-container">
    <h1 class="title">Регистрация</h1>

    <form @submit.prevent="handleRegister" class="registration-form">
      <p v-if="successMessage" class="success-text" role="status">
        {{ successMessage }}
      </p>

      <p v-if="errorMessage" class="error-text" role="alert">
        {{ errorMessage }}
      </p>

      <label class="field-label">Логин</label>
      <input
        type="text"
        v-model="registerForm.username"
        class="form-control"
        autocomplete="username"
        required
      />

      <label class="field-label">Почта</label>
      <input
        type="email"
        v-model="registerForm.email"
        class="form-control"
        autocomplete="email"
        required
      />

      <label class="field-label">Пароль</label>
      <input
        type="password"
        v-model="registerForm.password"
        class="form-control"
        autocomplete="new-password"
        required
      />

      <div class="back">
        <button type="button" class="link-btn" @click="$emit('switch-login')">
          Уже зарегистрированы? Войдите, чтобы продолжить
        </button>
      </div>

      <button class="button submit-btn" type="submit" :disabled="submitting">
        {{ submitting ? 'Регистрация...' : 'Зарегистрироваться' }}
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

const emit = defineEmits(['registered', 'switch-login'])

const submitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const registerForm = ref({
  username: '',
  email: '',
  password: '',
})

function parseRegisterError(status, data) {
  if (data && typeof data.error === 'string') {
    return data.field ? `Ошибка в поле «${data.field}»: ${data.error}` : data.error
  }
  if (data && typeof data.detail === 'string') {
    return data.detail
  }
  if (status === 400) return 'Проверьте корректность логина, почты и пароля (400).'
  if (status === 409) return 'Пользователь с таким логином уже существует (409).'
  return `Ошибка регистрации (статус ${status}).`
}

const handleRegister = async () => {
  if (submitting.value) return
  submitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const res = await fetch(`${props.apiUrl}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username: registerForm.value.username.trim(),
        email: registerForm.value.email.trim(),
        password: registerForm.value.password,
      }),
    })

    let data = null
    try {
      data = await res.json()
    } catch {
      data = null
    }

    if (res.ok) {
      const createdUsername = data?.username || registerForm.value.username.trim()
      registerForm.value = { username: '', email: '', password: '' }
      successMessage.value = `Регистрация «${createdUsername}» успешна! Теперь войдите.`
      emit('registered', createdUsername)
    } else {
      errorMessage.value = parseRegisterError(res.status, data)
    }
  } catch {
    errorMessage.value = 'Не удалось подключиться к серверу'
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.title {
  text-align: center;
  margin-top: 24px;
  font-size: 46px;
  margin-bottom: 28px;
  color: #0f172a;
}

.registration-form {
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

.success-text {
  margin: 0 0 16px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #15803d;
  font-size: 14px;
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