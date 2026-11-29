
import hid
def battery():
    for d in hid.enumerate(0x05ac,0x024f):
        if (d['product_string'], d['interface_number'], d['usage_page'], d['usage']) != ('KD65 2.4G Dongle',3,0xff60,97):
            continue
        device=hid.device()
        try:
            device.open_path(d['path'])
            request=bytearray(33)
            request[1:3]=[32,1]
            request[32]=33
            device.write(bytes(request))
            for _ in range(3):
                reply=device.read(64,250)
                if reply[:3]==[32,1,0] and len(reply)==32 and sum(reply[:-1])%256 == reply[-1] and 0<reply[3]<=100:
                    return reply[3]
        finally:
            device.close()
if __name__=='__main__': print(battery())


def headset_battery():
    for info in hid.enumerate(0x291d, 0x385d):
        if (info['product_string'], info['usage_page'], info['usage']) != ('MCHOSE V9 PRO', 0xff90, 1):
            continue
        receiver = hid.device()
        try:
            receiver.open_path(info['path'])
            receiver.write(bytes([0x55, 0x65, 1]))
            for _ in range(3):
                reply = receiver.read(64, 300)
                if len(reply) >= 4 and reply[:2] == [0x55, 0x65]:
                    if reply[3] in (2, 3, 4) and reply[2] <= 100:
                        return reply[2]
                    return None
        finally:
            receiver.close()
