"""PD6 L1 reset block: documented component corners, not SPICE or power-on measurements."""
from itertools import product
import json
from dataclasses import dataclass
PARTS = {
    'U2': ('TPS389001DSER','https://www.ti.com/lit/ds/symlink/tps3890.pdf'),
    'U3': ('SN74LVC1G97DBVR','https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf'),
    'R21': ('8.66k 0.1%',''), 'R22': ('1.00k 0.1%',''),
    'R23': ('10k 1%',''), 'R24': ('4.7k 1%',''), 'R25': ('4.7k 1%',''),
    'R26': ('22R 1%',''),
    'C21': ('100nF C0G',''), 'C22': ('100nF C0G',''),
    'C23': ('100nF bypass',''), 'C24': ('100nF bypass','')
}
# U3 Fig.7-4: pin 1 tied low, external operands on pin 3 and pin 6.
NETS = {
    'U2': {1:'L1_RSTSENSE',2:'GND',3:'L1_RST3V3',4:'L1_RST3V3',5:'L1_RST_CT',6:'L1_SLOT_READY'},
    'U3': {1:'GND',2:'GND',3:'L1_SLOT_READY',4:'L1_PERST_DRV',5:'L1_RST3V3',6:'L1_HOST_READY'},
    'R21': {1:'L1_12V',2:'L1_RSTSENSE'}, 'R22':{1:'L1_RSTSENSE',2:'GND'},
    'R23': {1:'L1_RST3V3',2:'L1_SLOT_READY'}, 'R24':{1:'L1_HOST_READY',2:'GND'},
    'R25': {1:'L1_PERST0_N',2:'GND'}, 'R26':{1:'L1_PERST_DRV',2:'L1_PERST0_N'},
    'C21': {1:'L1_RST_CT',2:'GND'}, 'C22':{1:'L1_RST_CT',2:'GND'},
    'C23': {1:'L1_RST3V3',2:'GND'}, 'C24':{1:'L1_RST3V3',2:'GND'},
}
PIN_NAMES = {
    'U2':{1:('SENSE','input'),2:('GND','power_in'),3:('MR#','input'),
          4:('VDD','power_in'),5:('CT','passive'),6:('RESET#','open_collector')},
    'U3':{1:('B','input'),2:('GND','power_in'),3:('A','input'),
          4:('Y','output'),5:('VCC','power_in'),6:('C','input')},
}
DATASHEET_SHA256 = {
    'TI TPS3890 SLVSD65A':'ee79599730e7606ba9718d9820b411020e3dcd9ff7d44572f8ee63fead15b9d0',
    'TI SN74LVC1G97 SCES416O':'e329ed48af78c08ebbb3be8954a1a44fc44741718c26281891e5ed0e5a17a943',
    'SNIA SFF-TA-1009 4.1a':'81c28f0e3e3ec860bafbe407255c9ff0045d8f5b0be53816e13f2a04a0d997c7',
}

def corners():
    values=[]
    # Include initial tolerance plus TCR and an explicit allowance (±0.4% each).
    for rt,rb,ref,ib,h in product((8660*.996,8660*1.004),(1000*.996,1000*1.004),
                                  (1.15*.99,1.15*1.01),(-100e-9,100e-9),(.00325,.00825)):
        vfall=ref*(1+rt/rb)+ib*rt
        vrise=ref*(1+h)*(1+rt/rb)+ib*rt
        values.append((vfall,vrise))
    # Effective CT tolerance ±10% (including assembly effects); reserve ±20 nA total leakage.
    tmin=180e-9*1.17/(1.35e-6+20e-9)
    tmax=220e-9*1.29/(.90e-6-20e-9)+25e-6 # nominal startup-offset term; engineering bound
    # 2.4V / 0.45V bounds at VCC>=3V and far higher current than the modeled output load.
    # Series drop uses full cold/max load; it also bounds the far-side low voltage.
    max_high_load=(3.465/(4700*.99)+100e-6)
    return {'fall_V':[min(x[0] for x in values),max(x[0] for x in values)],
            'rise_V':[min(x[1] for x in values),max(x[1] for x in values)],
            'CT_charge_delay_estimate_ms':[tmin*1000,tmax*1000],
            'powered_PIN_min_high_V':2.4-max_high_load*22*1.01,
            'powered_PIN_max_low_V':.45+100e-6*22*1.01,
            'VDD_0_PIN_max_V':(100e-6+10e-6)*4700*1.01,
            'nominal_VDD_assumed_for_logic_V':[3.135,3.465],
            'supervisor_logic_boundary':'unverified below regulated VDD except VDD=0 static case',
            'input_data_sha256':DATASHEET_SHA256}

@dataclass
class HeldReset:
    """Discrete timing assertion model. Assumes RST3V3 valid and clean threshold crossings."""
    vfall:float
    vrise:float
    minimum_wait:float
    began:float|None=None
    def release(self, at:float, supply:float, host_ready:bool):
        if supply<self.vfall:
            self.began=None
        elif supply>=self.vrise and self.began is None:
            self.began=at
        return bool(host_ready and self.began is not None and at-self.began>=self.minimum_wait)

if __name__=='__main__':
    print(json.dumps(corners(),indent=2,sort_keys=True))
