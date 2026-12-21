`default_nettype none
`timescale 1ns / 1ps
// Behavioural model of src/clkgen_sc.v for the RTL simulation (same ports, same structure, delays chosen like the typical edge times of the cells):
// gate 0.1 ns, non-overlap gap 3 ns, early/late edge 3 ns, comparator clock 20 ns.  Not used for synthesis.
module clkgen_sc (
    input  wire clk,
    output wire p1a, p1ab, p1, p1b, p2, p2b, cc
);
  wire clkb, p1r, p2r, p1d, p2d, p1e, p1c;
  assign #0.1 clkb = ~clk;
  assign #0.2 p1r  = ~(clkb | p2d);
  assign #0.2 p2r  = ~(clk | p1d);
  assign #3   p1d  = p1;
  assign #3   p2d  = p2;
  assign #0.3 p1a  = p1r;
  assign #0.1 p1ab = ~p1a;
  assign #3   p1e  = p1a;
  assign #0.3 p1   = p1e;
  assign #0.1 p1b  = ~p1;
  assign #0.3 p2   = p2r;
  assign #0.1 p2b  = ~p2;
  assign #20  p1c  = p1a;
  assign #0.2 cc   = p1a & p1c;
endmodule
