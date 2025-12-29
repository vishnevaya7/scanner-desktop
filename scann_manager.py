from typing import Optional
from platform_logic import is_platform, \
    barcode_to_platform  # Предполагаем, что barcode_to_platform импортируется из platform_logic


class Data:
    _instance: Optional['Data'] = None
    platform: Optional[int] = None
    product: Optional[int] = None
    _initialized: bool = False

    def __new__(cls) -> 'Data':
        if cls._instance is None:
            cls._instance = super(Data, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, platform: Optional[int] = None, product: Optional[int] = None) -> None:
        if not self._initialized:
            self.platform = platform
            self.product = product
            self._initialized = True

    def reset(self) -> None:
        """Метод для сброса данных, если нужно (опционально)"""
        self.platform = None
        self.product = None
        self._initialized = False

    def to_dict(self) -> dict:
        """Конвертирует объект Data в JSON-сериализуемый dict"""
        return {
            'platform': self.platform,
            'product': self.product
        }


# Глобальная ссылка на singleton
data: Data = Data()


def barcode_processing(barcode: int) -> Optional[dict]:
    # Тип barcode — int (число)
    if barcode:
        if is_platform(barcode):
            # Используем singleton: присваиваем platform
            data.platform = barcode_to_platform(barcode)
            data.product = None
            print(f'Пирамида: {data.platform}')
            return data.to_dict()
        elif data.platform is not None:
            # Присваиваем product к существующему singleton
            data.product = barcode
            print(f'{data.platform}: {data.product}')
            return data.to_dict()
    return None