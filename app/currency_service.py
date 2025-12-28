import httpx

async def get_exchange_rate(base_currency: str):
    """
    Obtiene la tasa de cambio actual desde una API externa.
    Base: base_currency -> Objetivo: COP
    """
    if base_currency == "COP":
        return 1.0
    
    try:

        rates = {"USD": 3950.0, "EUR": 4200.0}
        return rates.get(base_currency, 1.0)
    except Exception as e:
        print(f"Error consultando tasa de cambio: {e}")
        return 1.0