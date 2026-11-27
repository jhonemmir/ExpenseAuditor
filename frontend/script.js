const { createApp, ref, computed, onMounted, onUnmounted, nextTick } = Vue;

// Mismo origen: el backend sirve /frontend y la API en el mismo host.
const API_BASE = "";
const TOKEN_KEY = "expense_auditor_token";
const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];

createApp({
    setup() {
        // ---------- Sesión ----------
        const token = ref("");
        const user = ref(null);
        const authReady = ref(false);
        const authMode = ref("login");
        const authForm = ref({ email: "", full_name: "", password: "" });
        const authError = ref("");
        const authLoading = ref(false);
        const isAdmin = computed(() => !!user.value && user.value.role === "admin");

        // ---------- Gastos ----------
        const expenses = ref([]);
        const active = ref(false);
        const uploading = ref(false);
        const currency = ref("COP");
        const errorMessage = ref("");
        let pollTimer = null;

        const authHeaders = () =>
            token.value ? { Authorization: `Bearer ${token.value}` } : {};

        const clearSession = () => {
            clearTimeout(pollTimer);
            token.value = "";
            user.value = null;
            expenses.value = [];
            localStorage.removeItem(TOKEN_KEY);
        };

        const handleUnauthorized = async () => {
            clearSession();
            authError.value = "Tu sesión expiró. Inicia sesión de nuevo.";
            await nextTick();
            gsap.to(".auth-anim", { opacity: 1, y: 0, duration: 0.6 });
        };

        const logout = async () => {
            clearSession();
            authMode.value = "login";
            authError.value = "";
            authForm.value.password = "";
            await nextTick();
            gsap.fromTo(
                ".auth-anim",
                { opacity: 0, y: 12 },
                { opacity: 1, y: 0, duration: 0.6, stagger: 0.1 }
            );
        };

        const switchAuth = (mode) => {
            authMode.value = mode;
            authError.value = "";
            authForm.value.password = "";
        };

        const formatError = (data) => {
            if (!data) return "Error inesperado.";
            if (typeof data.detail === "string") return data.detail;
            if (Array.isArray(data.detail)) {
                return data.detail.map((item) => item.msg).join(". ");
            }
            return "Error inesperado.";
        };

        // ---------- API ----------
        const loadMe = async () => {
            const res = await fetch(`${API_BASE}/auth/me`, { headers: authHeaders() });
            if (!res.ok) throw new Error("Sesión inválida");
            user.value = await res.json();
        };

        const fetchExpenses = async () => {
            if (!token.value) return;
            try {
                const res = await fetch(`${API_BASE}/expenses/`, {
                    headers: authHeaders(),
                });
                if (res.status === 401) {
                    await handleUnauthorized();
                    return;
                }
                if (!res.ok) throw new Error(`HTTP ${res.status}`);
                expenses.value = await res.json();
            } catch (err) {
                console.error("Error obteniendo gastos:", err);
            }
        };

        const pollWhileProcessing = () => {
            clearTimeout(pollTimer);
            const tick = async () => {
                if (!token.value) return;
                await fetchExpenses();
                if (token.value && expenses.value.some((e) => e.status === "processing")) {
                    pollTimer = setTimeout(tick, 3000);
                }
            };
            pollTimer = setTimeout(tick, 2000);
        };

        const submitAuth = async () => {
            authError.value = "";
            authLoading.value = true;

            try {
                if (authMode.value === "register") {
                    const res = await fetch(`${API_BASE}/auth/register`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            email: authForm.value.email,
                            full_name: authForm.value.full_name || null,
                            password: authForm.value.password,
                        }),
                    });
                    const data = await res.json().catch(() => ({}));
                    if (!res.ok) {
                        authError.value = formatError(data);
                        return;
                    }
                    authMode.value = "login"; // tras registrar, iniciamos sesión
                }

                const body = new URLSearchParams();
                body.append("username", authForm.value.email);
                body.append("password", authForm.value.password);

                const res = await fetch(`${API_BASE}/auth/login`, {
                    method: "POST",
                    headers: { "Content-Type": "application/x-www-form-urlencoded" },
                    body,
                });
                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    authError.value = formatError(data);
                    return;
                }

                token.value = data.access_token;
                user.value = data.user;
                localStorage.setItem(TOKEN_KEY, token.value);
                authForm.value.password = "";

                await fetchExpenses();
                if (expenses.value.some((e) => e.status === "processing")) {
                    pollWhileProcessing();
                }

                await nextTick();
                animateApp();
            } catch (err) {
                console.error(err);
                authError.value = "No se pudo conectar con el servidor.";
            } finally {
                authLoading.value = false;
            }
        };

        // ---------- Subida ----------
        const validateFile = (file) => {
            if (!file) return "No se seleccionó ningún archivo.";
            if (!ALLOWED_TYPES.includes(file.type)) {
                return "Formato no soportado: usa JPG, PNG o WebP.";
            }
            if (file.size > MAX_FILE_BYTES) {
                return "El archivo supera el límite de 5 MB.";
            }
            return "";
        };

        const onFileSelect = (e) => {
            uploadFile(e.target.files[0]);
            e.target.value = ""; // permite volver a elegir el mismo archivo
        };

        const onDrop = (e) => {
            active.value = false;
            uploadFile(e.dataTransfer.files[0]);
        };

        const uploadFile = async (file) => {
            if (uploading.value) return;
            errorMessage.value = "";

            const validationError = validateFile(file);
            if (validationError) {
                errorMessage.value = validationError;
                return;
            }
            if (!token.value) {
                await handleUnauthorized();
                return;
            }

            uploading.value = true;
            const formData = new FormData();
            formData.append("file", file);
            formData.append("currency", currency.value);

            try {
                const res = await fetch(`${API_BASE}/expenses/`, {
                    method: "POST",
                    headers: authHeaders(),
                    body: formData,
                });
                const data = await res.json().catch(() => ({}));

                if (res.status === 401) {
                    await handleUnauthorized();
                    return;
                }
                if (res.status === 409) {
                    errorMessage.value =
                        data.detail || "Este recibo ya fue registrado (posible fraude).";
                    return;
                }
                if (!res.ok) {
                    errorMessage.value =
                        data.detail || `Error al subir el recibo (HTTP ${res.status}).`;
                    return;
                }

                expenses.value.unshift(data);
                pollWhileProcessing();
            } catch (err) {
                console.error(err);
                errorMessage.value = "No se pudo conectar con el servidor.";
            } finally {
                uploading.value = false;
            }
        };

        const downloadReport = async () => {
            errorMessage.value = "";
            try {
                const res = await fetch(`${API_BASE}/expenses/export/excel`, {
                    headers: authHeaders(),
                });
                if (res.status === 401) {
                    await handleUnauthorized();
                    return;
                }
                if (!res.ok) {
                    errorMessage.value = "No se pudo generar el reporte.";
                    return;
                }

                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = "reporte_gastos_auditados.xlsx";
                document.body.appendChild(link);
                link.click();
                link.remove();
                URL.revokeObjectURL(url);
            } catch (err) {
                console.error(err);
                errorMessage.value = "No se pudo descargar el reporte.";
            }
        };

        // ---------- Presentación ----------
        const formatMoney = (value) => {
            if (value === null || value === undefined || value === "") return "---";
            return Number(value).toLocaleString("es-CO");
        };

        const statusClass = (s) => {
            if (s === "approved") return "bg-green-100 text-green-700";
            if (s === "processing") return "bg-yellow-100 text-yellow-700";
            if (s === "manual_review") return "bg-orange-100 text-orange-700";
            return "bg-red-100 text-red-700";
        };

        const roleBadgeClass = () =>
            isAdmin.value
                ? "bg-purple-100 text-purple-700"
                : "bg-slate-100 text-slate-600";

        const animateApp = () => {
            gsap.to(".header-anim", { opacity: 1, y: 0, duration: 0.7 });
            gsap.to(".form-anim", { opacity: 1, y: 0, duration: 0.7, delay: 0.1 });
            gsap.to(".list-anim", {
                opacity: 1,
                y: 0,
                duration: 0.7,
                delay: 0.2,
                stagger: 0.05,
            });
        };

        onMounted(async () => {
            const stored = localStorage.getItem(TOKEN_KEY);
            if (stored) {
                token.value = stored;
                try {
                    await loadMe();
                    await fetchExpenses();
                } catch (err) {
                    clearSession();
                }
            }

            authReady.value = true;
            await nextTick();

            if (token.value) {
                animateApp();
                if (expenses.value.some((e) => e.status === "processing")) {
                    pollWhileProcessing();
                }
            } else {
                gsap.fromTo(
                    ".auth-anim",
                    { opacity: 0, y: 12 },
                    { opacity: 1, y: 0, duration: 0.6, stagger: 0.1 }
                );
            }
        });

        onUnmounted(() => clearTimeout(pollTimer));

        return {
            token,
            user,
            authReady,
            authMode,
            authForm,
            authError,
            authLoading,
            isAdmin,
            expenses,
            active,
            uploading,
            currency,
            errorMessage,
            switchAuth,
            submitAuth,
            logout,
            onFileSelect,
            onDrop,
            statusClass,
            roleBadgeClass,
            downloadReport,
            formatMoney,
        };
    },
}).mount("#app");
