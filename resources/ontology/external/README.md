# HiCO Turtle input for Core snapshots

`hico-2020-03-31.ttl` is a byte-pinned Turtle serialization of [HiCO 2.0](https://github.com/marilenadaquino/hico/blob/a8d11ca695ba9552aead3ae45a0cd4f0f1db3b22/current/hico.owl), credited to Marilena Daquino and the HiCO contributors. The source ontology states [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode) rights. The adjacent provenance JSON gives the exact source, conversion tool and output hashes. This file is an external input; it is not a Core source edit.

To reproduce it, download the pinned source file as `hico.owl` and the [ROBOT v1.9.10 jar](https://github.com/ontodev/robot/releases/tag/v1.9.10) as `robot-1.9.10.jar`. Verify both SHA-256 hashes in the provenance JSON, then run:

```text
java -jar robot-1.9.10.jar convert -i hico.owl --format ttl -o hico-2020-03-31.ttl
```

Verify the resulting Turtle SHA-256 against the provenance JSON before committing or using it. Runtime snapshot resolution reads this Turtle through the same verified Git source reader as every other module; ROBOT is only a preparation tool.
