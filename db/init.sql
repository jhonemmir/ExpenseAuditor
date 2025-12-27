
# Tabla de Usuarios con Roles
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(100) UNIQUE NOT NULL,
    full_name VARCHAR(100),
    role VARCHAR(20) DEFAULT 'employee',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

# Tabla de Recibos (Gastos) Mejorada
CREATE TABLE expenses (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id),
    
# Ruta y Huella Digital (Para evitar duplicados)
    image_path VARCHAR(255) NOT NULL,
    image_hash VARCHAR(64) NOT NULL,
    
    status VARCHAR(20) DEFAULT 'processing',
    
    -- Datos Financieros Multi-divisa
    extracted_merchant VARCHAR(100),
    extracted_date DATE,
    original_amount DECIMAL(10, 2),
    original_currency CHAR(3) DEFAULT 'COP', -- USD, EUR, etc.
    exchange_rate DECIMAL(10, 4) DEFAULT 1.0, -- Tasa del día
    converted_amount_cop DECIMAL(10, 2), -- Valor normalizado para reportes
    
    -- Auditoría del Sistema
    confidence_score FLOAT,
    fraud_flag BOOLEAN DEFAULT FALSE,
    rejection_reason TEXT,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índices para búsquedas rápidas (Optimización de Base de Datos)
CREATE INDEX idx_expenses_user ON expenses(user_id);
CREATE INDEX idx_expenses_status ON expenses(status);
CREATE INDEX idx_expenses_hash ON expenses(image_hash); -- Clave para detectar duplicados rápido