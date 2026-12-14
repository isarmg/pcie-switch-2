"""Gen6 lane/geometry checks and ideal TEM dielectric-only loss screening."""
import math

C_M_S = 299_792_458
NYQUIST_HZ = 16e9
DK_TYP_14_GHZ = 3.08
DF_TYP_14_GHZ = 0.0012


def dielectric_db(length_mm, dk, df, frequency_hz):
    # TEM small-loss approximation: alpha_d = beta * tan(delta) / 2.
    return 20 / math.log(10) * math.pi * frequency_hz / C_M_S * math.sqrt(dk) * df * length_mm * 1e-3


def lane_total(slots, upstream):
    return 4 * slots + upstream


def row_mm(slots, pitch_mm, drive_mm):
    return (slots - 1) * pitch_mm + drive_mm


def main():
    print("Gen6 prelayout only; Dk/Df at 16 GHz below are assumed, not measured.")
    for slots, upstream in ((15, 16), (15, 8), (12, 16)):
        print(f"{slots} x4 slots + x{upstream} upstream: {lane_total(slots, upstream)} lanes")
    print(f"15 stock 9.5 mm drives with zero gaps: {row_mm(15, 9.5, 9.5):.1f} mm (123 mm available).")
    print("length_mm,assumed_df,dielectric_only_dB_at_16GHz")
    for length in (40, 80, 120):
        for df in (DF_TYP_14_GHZ, 0.0016, 0.0020):
            loss = dielectric_db(length, DK_TYP_14_GHZ, df, NYQUIST_HZ)
            print(f"{length},{df:.4f},{loss:.3f}")


if __name__ == "__main__":
    main()
