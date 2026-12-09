"""CVFPU behavioral testbench: IEEE-754 binary32 add/mul, invalid NaN, and fp16 conversion."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
lanes = int(k.get("lanes", 1))
fp16 = bool(k.get("fp16", True))

(out / f"Cvfpu{label}Tb.bsv").write_text(f'''package Cvfpu{label}Tb;

import ConfigReg::*;
import RegIf::*;
import Cvfpu::*;

(* synthesize *)
module mkCvfpu{label}Tb(Empty);
  CvfpuIfc#(8, 32, {lanes}) dut <- mkCvfpu(CvfpuCfg {{ fp16: {str(fp16).title()} }});
  Reg#(Bit#(8)) step <- mkConfigReg(0);
  Reg#(Bool) bad <- mkConfigReg(False);
  Reg#(Bool) irqObs <- mkConfigReg(False);
  Reg#(Bit#(16)) wdCyc <- mkConfigReg(0);

  rule watchdog;
    wdCyc <= wdCyc + 1;
    if (wdCyc > 500) begin $display("FAIL TIMEOUT CvfpuTb"); $finish(1); end
  endrule

  rule obs_irq;
    irqObs <= dut.irq;
  endrule

  rule run;
    Bool failNow = False;
    case (step)
      0: noAction;
      1: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h3, wstrb: 4'hF }});
      end
      2: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd0, wstrb: 4'hF }}); // add
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'h3FC0_0000, wstrb: 4'hF }}); // 1.5
      end
      4: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h0C, write: True, wdata: 32'h4010_0000, wstrb: 4'hF }}); // 2.25
      end
      5: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      8: begin
        let rs <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (!irqObs || rs.rdata != 32'h4070_0000) begin $display("FAIL add=%08h irq=%b", rs.rdata, irqObs); failNow = True; end
      end
      9: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd1, wstrb: 4'hF }}); // mul
      end
      10: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'h3FC0_0000, wstrb: 4'hF }}); // 1.5
      end
      11: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h0C, write: True, wdata: 32'h4000_0000, wstrb: 4'hF }}); // 2.0
      end
      12: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      15: begin
        let rs <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (rs.rdata != 32'h4040_0000) begin $display("FAIL mul=%08h", rs.rdata); failNow = True; end
      end
      16: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd0, wstrb: 4'hF }});
      end
      17: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'h7F80_0000, wstrb: 4'hF }}); // +Inf
      end
      18: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h0C, write: True, wdata: 32'hFF80_0000, wstrb: 4'hF }}); // -Inf
      end
      19: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      22: begin
        let fl <- dut.regs.access(RegReq {{ addr: 8'h1C, write: False, wdata: 0, wstrb: 4'hF }});
        if (fl.rdata[4] != 1'b1) begin $display("FAIL NV=%08h", fl.rdata); failNow = True; end
      end
      23: begin
        if ({str(fp16).title()}) begin
          let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd3, wstrb: 4'hF }});
        end
      end
      24: begin
        if ({str(fp16).title()}) begin
          let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'h0000_3E00, wstrb: 4'hF }});
        end
      end
      25: begin
        if ({str(fp16).title()}) begin
          let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
        end
      end
      28: begin
        if ({str(fp16).title()}) begin
          let rs <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
          if (rs.rdata != 32'h3FC0_0000) begin $display("FAIL fp16=%08h", rs.rdata); failNow = True; end
        end
      end
      default: if (step >= 30) begin
        if (bad || failNow) $finish(1);
        else begin $display("PASS CvfpuTb"); $finish(0); end
      end
    endcase
    if (failNow) bad <= True;
    step <= step + 1;
  endrule
endmodule

endpackage
''', encoding="utf-8", newline="\n")
