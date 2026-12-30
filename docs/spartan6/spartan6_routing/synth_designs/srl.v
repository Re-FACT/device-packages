// SRL32: fixed and addressed taps
module srl (input clk, input ce, input d, input [4:0] a, output q20, output q40, output qv);
  reg [19:0] s20 = 0;
  reg [39:0] s40 = 0;
  reg [31:0] sv = 0;
  always @(posedge clk) if (ce) begin s20 <= {s20[18:0], d}; s40 <= {s40[38:0], ~d}; end
  always @(posedge clk) if (ce) sv <= {sv[30:0], d ^ a[0]};
  assign q20 = s20[19];
  assign q40 = s40[39];
  assign qv = sv[a];
endmodule
