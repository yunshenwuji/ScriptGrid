import logging
import numpy as np
from PIL import Image

from ocr.runtime import check_cancelled

logger = logging.getLogger(__name__)

def read_rle_bytes(ods_bytes):

    pixels = []
    line_builder = []

    i = 0
    while i < len(ods_bytes):
        if ods_bytes[i]:
            incr = 1
            color = ods_bytes[i]
            length = 1
        else:
            check = ods_bytes[i+1]
            if check == 0:
                incr = 2
                color = 0
                length = 0
                pixels.append(line_builder)
                line_builder = []
            elif check < 64:
                incr = 2
                color = 0
                length = check
            elif check < 128:
                incr = 3
                color = 0
                length = ((check - 64) << 8) + ods_bytes[i + 2]
            elif check < 192:
                incr = 3
                color = ods_bytes[i+2]
                length = check - 128
            else:
                incr = 4
                color = ods_bytes[i+3]
                length = ((check - 192) << 8) + ods_bytes[i + 2]
        line_builder.extend([color]*length)
        i += incr

    if line_builder:
        logger.warning(f'Probably an error; hanging pixels: {line_builder}')

    return pixels
                        
def ycbcr2rgb(ar):
    xform = np.array([[1, 0, 1.402], [1, -0.34414, -.71414], [1, 1.772, 0]])
    rgb = ar.astype(float)
    # Subtracting by 128 the R and G channels
    rgb[:,[1,2]] -= 128
    #.dot is multiplication of the matrices and xform.T is a transpose of the array axes
    rgb = rgb.dot(xform.T)
    # Makes any pixel value greater than 255 just be 255 (Max for RGB colorspace)
    np.putmask(rgb, rgb > 255, 255)
    # Sets any pixel value less than 0 to 0 (Min for RGB colorspace)
    np.putmask(rgb, rgb < 0, 0)
    return np.uint8(rgb)

def _decode_rle_plane(ods):
    """直接填充索引图；短行仍按旧实现从左侧补入调色板索引 255。"""
    if ods.width <= 0 or ods.height <= 0:
        raise ValueError('ODS 图像尺寸不合法')
    data = ods.img_data
    # 每个已结束的行至少占两个 RLE 字节，避免仅凭畸形高度分配巨大数组。
    allocated_height = min(ods.height, len(data) // 2)
    if allocated_height == 0:
        raise ValueError('RLE 数据中没有完整像素行')
    pixels = np.full((allocated_height, ods.width), 255, dtype=np.uint8)
    offset = row = column = 0
    while offset < len(data):
        color = data[offset]
        offset += 1
        length = 1
        if color == 0:
            if offset >= len(data):
                raise ValueError('RLE 控制字节被截断')
            control = data[offset]
            offset += 1
            if control == 0:
                check_cancelled()
                if row >= allocated_height:
                    raise ValueError('RLE 行数超过图像高度')
                if column and column < ods.width:
                    pixels[row, ods.width - column:] = pixels[row, :column].copy()
                    pixels[row, :ods.width - column] = 255
                row += 1
                column = 0
                continue
            length = control & 0x3f
            if control & 0x40:
                if offset >= len(data):
                    raise ValueError('RLE 长度字节被截断')
                length = (length << 8) + data[offset]
                offset += 1
            if control & 0x80:
                if offset >= len(data):
                    raise ValueError('RLE 颜色字节被截断')
                color = data[offset]
                offset += 1
        if row >= allocated_height or column + length > ods.width:
            raise ValueError('RLE 像素超出图像边界')
        pixels[row, column:column + length] = color
        column += length
    if column:
        logger.warning('RLE 存在未结束的像素行，按原规则忽略该行')
    return pixels[:row]


def px_rgb_a(ods, pds, swap):
    px = _decode_rle_plane(ods)
    
    # Extract the YCbCrA palette data, swapping channels if requested.
    if swap:
        ycbcr = np.array([(entry.Y, entry.Cb, entry.Cr) for entry in pds.palette])
    else:
        ycbcr = np.array([(entry.Y, entry.Cr, entry.Cb) for entry in pds.palette])
    
    rgb = ycbcr2rgb(ycbcr)
    
    # Separate the Alpha channel from the YCbCr palette data
    alpha_palette = np.asarray([entry.Alpha for entry in pds.palette], dtype=np.uint8)
    a = alpha_palette[px]

    return px, rgb, a

def make_image(ods, pds, swap=False):
    px, rgb, a = px_rgb_a(ods, pds, swap)
    alpha = Image.fromarray(a, mode='L')
    img = Image.fromarray(px, mode='P')
    # Pillow 13 要求一维调色板数据；显式字节化保持原 RGB 索引与像素不变。
    img.putpalette(rgb.tobytes())
    img.putalpha(alpha)
    return img
