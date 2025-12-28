const { createApp, ref, onMounted } = Vue;

createApp({
    setup() {
        const expenses = ref([]);
        const active = ref(false);
        const uploading = ref(false);
        const currency = ref("COP"); // Valor por defecto

        const fetchExpenses = async () => {
            try {
                const res = await fetch('http://localhost:8000/expenses/');
                if (res.ok) {
                    const data = await res.json();
                    expenses.value = data;
                }
            } catch (err) {
                console.error("Error obteniendo gastos:", err);
            }
        };

        const onFileSelect = (e) => uploadFile(e.target.files[0]);
        
        const onDrop = (e) => {
            active.value = false;
            uploadFile(e.dataTransfer.files[0]);
        };

        const uploadFile = async (file) => {
            if (!file) return;
            uploading.value = true;
            
            const formData = new FormData();
            formData.append('file', file);
            formData.append('currency', currency.value); 

            try {
                const res = await fetch('http://localhost:8000/expenses/', {
                    method: 'POST',
                    body: formData
                });
                
                if (res.status === 409) {
                    alert("⚠️ ¡Posible Fraude! Este recibo ya fue registrado.");
                } else {
                    const data = await res.json();
                    expenses.value.unshift(data);
                    setTimeout(fetchExpenses, 4000);
                }
            } catch (err) {
                console.error(err);
            } finally {
                uploading.value = false;
            }
        };

        const downloadReport = () => {
            window.location.href = 'http://localhost:8000/expenses/export/excel';
        };

        const statusClass = (s) => {
            if (s === 'approved') return 'bg-green-100 text-green-700';
            if (s === 'processing') return 'bg-yellow-100 text-yellow-700';
            if (s === 'manual_review') return 'bg-orange-100 text-orange-700';
            return 'bg-red-100 text-red-700';
        };

        onMounted(() => {
            fetchExpenses();

            // Animaciones GSAP
            gsap.to(".header-anim", { opacity: 1, y: 20, duration: 0.8 });
            gsap.to(".form-anim", { opacity: 1, y: 0, duration: 0.8, delay: 0.2 });
            gsap.to(".list-anim", { opacity: 1, y: 0, duration: 0.8, delay: 0.4 });
        });

        return { expenses, active, uploading, currency, onFileSelect, onDrop, statusClass, downloadReport };
    }
}).mount('#app');