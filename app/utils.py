import hashlib

def calculate_image_hash(file_content: bytes) -> str:
    
    sha256_hash = hashlib.sha256()
    # Actualizamos el hash con el contenido (bytes)
    sha256_hash.update(file_content)
    return sha256_hash.hexdigest()