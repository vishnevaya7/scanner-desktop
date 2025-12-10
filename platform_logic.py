def barcode_to_platform(barcode):
    return barcode - 10000000

def is_platform(barcode):
    if 10000001 <= barcode <= 10000099:
        return True
    return False