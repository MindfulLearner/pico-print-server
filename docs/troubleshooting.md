# Troubleshooting

See why a job is waiting with `lpstat -l -p PRINTER_NAME`, and what the Pico sees at `http://PICO_ADDRESS/status`.

**The Pico does not see the printer.** Check the cable and that the printer is on. Ours sometimes lost the printer until the Pico restarted, so the CUPS backend restarts it by itself, at most once every 10 minutes.

**The printer says it is busy but prints anyway.** Our ML-2160 reports `BUSY` after every job and while saving power. That is why the Pico looks only at the paper and error signals.

**The job is done but no page came out.** The printer does not say when it has finished. "Sent" means that it accepted all the data.

**A page came out twice.** If the connection drops halfway, CUPS sends the whole job again.

**The Pico goes offline at night.** Check where its power comes from. Ours was plugged into a computer and went off with it; a wall charger solved it.

**Changes to a file on the Pico are refused.** If you use CircuitPython's web workflow, first eject the `CIRCUITPY` drive from any computer connected by USB.
