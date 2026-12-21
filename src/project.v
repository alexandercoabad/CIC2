/*
 * Copyright (c) 2026
 * SPDX-License-Identifier: Apache-2.0
 *
 * CIC2 decimator for a 1-bit delta-sigma bitstream (R = 128, 15-bit word, 10-bit output code)
 * together with the standard-cell clock generator of the 1.8 V modulator (clkgen_sc.v).
 * ui_in[0]    : bitstream input (1 = high), sampled on every rising clock edge
 * ui_in[1]    : clock input of the clock generator (connect it to the same clock as clk; a separate pin so that clock-tree synthesis does not see the generator)
 * uo_out[7:0] : code[7:0]
 * uio_out[1:0]: code[9:8]
 * uio_out[2]  : p1a   (early sampling phase)      uio_out[3]: p1ab (its complement)
 * uio_out[4]  : p1    (late sampling phase)       uio_out[5]: p1b  (its complement)
 * uio_out[6]  : p2    (transfer phase)            uio_out[7]: p2b  (its complement)
 * uio_oe[7]   : cc    (comparator clock; there is no free output pin left, so it leaves on the uio_oe[7] pin)
 * code_valid is no longer an output (the 8 phase pins used its pin and the unused ones). The pads of uio[7:2] are not meant to be used on a chip:
 * these pins are wired inside the tile, not to pads.
 */

`default_nettype none

module tt_um_cic2_decimator (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  wire [9:0] code;
  wire       code_valid;
  wire       p1a, p1ab, p1, p1b, p2, p2b, cc;

  cic_adc_out u_dec (
      .clk       (clk),
      .rst_n     (rst_n),
      .din       (ui_in[0]),
      .code      (code),
      .code_valid(code_valid)
  );

  clkgen_sc u_clkgen (
      .clk (ui_in[1]),   // NOT the clk pin: CTS would build clock trees through the generator; see docs/info.md
      .p1a (p1a),
      .p1ab(p1ab),
      .p1  (p1),
      .p1b (p1b),
      .p2  (p2),
      .p2b (p2b),
      .cc  (cc)
  );

  assign uo_out  = code[7:0];
  assign uio_out = {p2b, p2, p1b, p1, p1ab, p1a, code[9:8]};
  assign uio_oe  = {cc, 7'b0000011};   // uio[1:0] are outputs; uio_oe[7] carries cc (see above)

  // List all unused signals to prevent warnings
  wire _unused = &{ena, ui_in[7:2], uio_in, code_valid, 1'b0};

endmodule
