"""CS5005 supplied support for E4. See FORMAT.md. Standard library only."""

def width(count):
    return max(1, (count-1).bit_length())


def _byte(value):
    if type(value) is not int or not 0 <= value <= 255:
        raise ValueError('expected a byte integer')
    return bytes([value])


def _finish(out, n):
    if len(out) != n:
        raise ValueError('decoded length disagrees with original-length header')
    return bytes(out)


def decode_lz77(tokens, n, W=64, L=32):
    out=bytearray()
    for i,(offset,length,next_byte) in enumerate(tokens):
        if type(offset) is not int or type(length) is not int:
            raise ValueError('integer offset and length required')
        if length == 0:
            if offset != 0 or next_byte is None:
                raise ValueError('invalid literal')
        else:
            if not (2 <= length <= L and 1 <= offset <= min(W,len(out)) and length <= offset):
                raise ValueError('invalid non-overlapping reference')
            start=len(out)-offset
            out.extend(out[start:start+length])
        if next_byte is None:
            if length == 0 or i != len(tokens)-1:
                raise ValueError('terminal token must be a final match')
        else:
            out.extend(_byte(next_byte))
    return _finish(out,n)


def bits_lz77(tokens, n, W=64, L=32):
    return 32 + sum(1 + width(W+1) + width(L+1) + (8 if t[2] is not None else 0)
                    for t in tokens)


def decode_rle(tokens, n):
    out=bytearray()
    for value,count in tokens:
        if type(count) is not int or not 1 <= count <= 255:
            raise ValueError('run count must be 1..255')
        out.extend(_byte(value)*count)
    return _finish(out,n)


def bits_rle(tokens, n):
    return 32 + 16*len(tokens)

