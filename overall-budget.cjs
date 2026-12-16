// Shared Storage Mini budget definitions; estimates, in watts, not hardware limits.
const electrical = {
  ratedEprW: 240, continuousEprW: 225, continuousInputA: 4.8,
  nominalV: 48, lowV: 45.6, nominalEprToSys: 0.94, lowEprToSys: 0.90,
  sysToLoads: 0.95, diskCount: 6, diskNameplateW: 25, otherLoadW: 15,
  chargeEfficiency: 0.94, chargeGuardW: 3, proposedChargeCapW: 80,
  batteryOnlySysW: 100, coldPlateTargetW: 200
};
const b = electrical;
const inputW = v => Math.min(b.continuousEprW, v * b.continuousInputA);
const sysAvailable = (v, eta) => inputW(v) * eta;
function steady(cpuW, perDiskW, v, eta) {
  const loads = cpuW + b.diskCount * perDiskW + b.otherLoadW;
  const sys = loads / b.sysToLoads;
  const available = sysAvailable(v, eta);
  const margin = available - sys;
  return {
    cpuW, perDiskW, loads, sys, available, margin,
    allDiskCeilingW: Math.min(b.diskNameplateW,
      Math.max(0,(available * b.sysToLoads - cpuW - b.otherLoadW) / b.diskCount)),
    modelCellChargeW: Math.min(b.proposedChargeCapW,
      Math.max(0, margin - b.chargeGuardW) * b.chargeEfficiency),
    // If the external supply can do it alone with no charging: minimum separate heat path.
    hostInputWithoutChargingW: margin >= 0 ? sys / eta : null,
    minHeatBypassAtColdCapW: margin >= 0 ? Math.max(0, sys/eta - b.coldPlateTargetW) : null
  };
}
const output = {
  full30Nominal: steady(30,25,b.nominalV,b.nominalEprToSys),
  full30Low: steady(30,25,b.lowV,b.lowEprToSys),
  eval50Nominal: steady(50,25,b.nominalV,b.nominalEprToSys),
  eval50Low: steady(50,25,b.lowV,b.lowEprToSys),
  batteryOnlyPerDiskAt30CpuW: (b.batteryOnlySysW*b.sysToLoads - 30 - b.otherLoadW)/b.diskCount,
  dock48vBusIllustrativeBeforeAuxW: 240/0.95 + 161.3865 + 3*12
};
function check() {
  if (!(output.full30Nominal.margin > 6 && output.full30Low.margin < 0
      && output.eval50Nominal.margin < 0 && output.eval50Low.margin < output.eval50Nominal.margin
      && output.full30Low.allDiskCeilingW < 25 && output.full30Low.modelCellChargeW === 0
      && output.batteryOnlyPerDiskAt30CpuW < 10
      && output.full30Nominal.minHeatBypassAtColdCapW > 18)) {
    throw new Error('Overall power-budget invariant failed');
  }
  return output;
}
if (typeof require !== 'undefined' && require.main === module) console.log(JSON.stringify(check(), null, 2));
if (typeof module !== 'undefined') module.exports = { electrical, steady, check };
