"""Reproducible first-pass calculations for the PD6 single E1.S 12 V branch."""
from itertools import product
import json

BOM = {
 'R1':(392000,'392k 0.1%'), 'R2':(47500,'47.5k 0.1%'),
 'R3':(453000,'453k 0.1%'), 'R4':(47000,'47k 0.1%'),
 'R5':(47000,'47k 0.1%'), 'R6':(5600,'5.6k 0.1%'),
 'R7':(750,'750R 1%'), 'R8':(127000,'127k 1%'),
 'C1':(1e-6,'1uF 50V X7R'), 'C2':(1e-7,'100nF 50V X7R'),
 'C3':(3.3e-9,'3.3nF 50V C0G 5%'), 'C4':(2.2e-9,'2.2nF 25V C0G 5%'),
}

# R/C orientation agrees with voltage division and label coordinates on the sheet.
NETS={
 'U1':{'1':'L1_EN_UVLO','2':'L1_OVLO','3':'L1_PG_MON','4':'L1_PGTH','5':'SYS_12V_REG',
       '6':'L1_12V','7':'L1_DVDT','8':'GND','9':'L1_ILM','10':'L1_ITIMER'},
 'R1':('SYS_12V_REG','L1_EN_UVLO'), 'R2':('L1_EN_UVLO','GND'),
 'R3':('SYS_12V_REG','L1_OVLO'), 'R4':('L1_OVLO','GND'),
 'R5':('L1_12V','L1_PGTH'), 'R6':('L1_PGTH','GND'),
 'R7':('L1_ILM','GND'), 'R8':('SYS_3V3_AUX','L1_PG_MON'),
 'C1':('SYS_12V_REG','GND'), 'C2':('L1_12V','GND'),
 'C3':('L1_DVDT','GND'), 'C4':('L1_ITIMER','GND'),
}

def divider(rhigh, rlow, threshold, leak):
    return threshold*(1+rhigh/rlow) + rhigh*leak

def corners(top,bottom,vlo,vhi,ilo,ihi):
    high,low=BOM[top][0],BOM[bottom][0]
    pts=[divider(topr,bottomr,v,i) for topr,bottomr,v,i in product(
         (high*.999,high*1.001),(low*.999,low*1.001),(vlo,vhi),(ilo,ihi))]
    return [min(pts),max(pts)]

def summarize():
    uv_on=corners('R1','R2',1.183,1.223,-.1e-6,.1e-6)
    ov_off=corners('R3','R4',1.183,1.223,-.1e-6,.1e-6)
    ov_recover=corners('R3','R4',1.076,1.116,-.1e-6,.1e-6)
    pg_on=corners('R5','R6',1.183,1.223,-.1e-6,.3e-6)
    pg_off=corners('R5','R6',1.076,1.116,-.1e-6,.3e-6)
    i_range=[3.96/1.01,4.84/.99]  # R tolerance scaled on top of the tested 750 ohm part limits.
    cds=BOM['C3'][0]*1e12
    ctimer=BOM['C4'][0]*1e9
    ramp_v_ms=2000/cds
    i_ssd_peak=37.5/10.8
    trace_budget_ohm=.05  # design allocation only, including hot harness contacts and copper.
    report={
      'part':'TPS259474LRPWR','connector_power_target_W':25,'e1s_max_100us_peak_W':37.5,
      'proposed_12V_bus_window_V':[11.7,12.3],'uv_on_V':uv_on,'ov_rising_off_V':ov_off,
      'ov_recover_threshold_only_V':ov_recover,'pg_rise_V':pg_on,'pg_fall_V':pg_off,
      'current_trip_A_scaled_for_1pct_R':i_range,'maximum_25W_drive_pulse_at_10p8V_A':i_ssd_peak,
      'drive_pulse_margin_to_min_trip_A':i_range[0]-i_ssd_peak,
      'itimer_interval_ms':[ctimer*.95*1.286/2.5,ctimer*1.05*1.741/1.2],
      'dvdT_typical_V_per_ms':ramp_v_ms,'rise_typical_12V_ms':12/ramp_v_ms,
      'capacitive_current_5uF_plus_local_0p1uF_est_mA':ramp_v_ms*5.1,
      'branch_min_drive_voltage_at_100us_peak_V':11.7-i_ssd_peak*(.045+trace_budget_ohm),
      'switch_drop_loss_at_25W_and_10p8V_W': .045*(25/10.8)**2,
      'harness_and_pcb_loop_ohm_target_max':trace_budget_ohm,
      'switch_drop_loss_at_100us_peak_W':.045*(i_ssd_peak)**2,
      'six_drives_sustained_only_W':150,'six_drive_100us_peaks_if_coincident_W':225,'spice_or_physical_run':False,
      'released_for_power_on':False,'hot_plug_qualified':False,
    }
    return report

if __name__=='__main__':
    print(json.dumps(summarize(),indent=2))
