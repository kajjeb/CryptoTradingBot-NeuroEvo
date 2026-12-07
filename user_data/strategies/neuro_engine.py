"""
neuro_engine.py - Minimal neuroevolution engine (Python twin of the ESP32 shared library).

Design goal: the genome layout matches a flat float array you could paste into
a C++ header, so the same 9-6-3 network runs on a PC, in Freqtrade, or on an ESP32.

Genome layout (row-major), for topology [9, 6, 3]:
    W1 (6x9), b1 (6), W2 (3x6), b2 (3)   -> 6*9 + 6 + 3*6 + 3 = 81 floats

Abbreviations used below:
    ANN / net = Artificial Neural Network
    W, b      = Weights (matrix) and bias (vector) of one layer
    tanh      = hyperbolic tangent activation, output in (-1, 1)
    argmax    = index of the largest output; that output "wins" (BUY / HOLD / SELL)
    GA        = Genetic Algorithm: keep the best, breed them, mutate, repeat
    genome    = the flat array of all weights and biases of one network
    pop       = population: all genomes of one generation
    elite     = best genomes copied unchanged into the next generation
    tournament_k = pick k random genomes, keep the fittest one as a parent
    sigma     = standard deviation of the random (Gaussian) mutation step
    rng       = random number generator (seeded, so runs are repeatable)
    JSON      = JavaScript Object Notation, a plain-text data format
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np


# ---------------------------------------------------------------- network ----
class Net:
    """Fixed-topology feed-forward net: tanh hidden layers, raw output (argmax)."""

    def __init__(self, topology: list[int]):
        self.topology = list(topology)
        self.shapes = [(topology[i + 1], topology[i]) for i in range(len(topology) - 1)]
        self.genome_size = sum(o * i + o for o, i in self.shapes)

    def unpack(self, genome: np.ndarray):
        layers, k = [], 0
        for o, i in self.shapes:
            W = genome[k:k + o * i].reshape(o, i); k += o * i
            b = genome[k:k + o];                   k += o
            layers.append((W, b))
        return layers

    def forward(self, genome: np.ndarray, X: np.ndarray) -> np.ndarray:
        """X: (n_samples, n_inputs) -> (n_samples, n_outputs). Vectorised over rows."""
        h = X
        layers = self.unpack(genome)
        for li, (W, b) in enumerate(layers):
            h = h @ W.T + b
            if li < len(layers) - 1:
                h = np.tanh(h)
        return h

    def act(self, genome: np.ndarray, X: np.ndarray) -> np.ndarray:
        """Returns action index per row: 0=BUY, 1=HOLD, 2=SELL."""
        return np.argmax(self.forward(genome, X), axis=1)


# -------------------------------------------------------- genetic search ----
@dataclass
class GAConfig:
    pop_size: int = 60
    generations: int = 80
    elite: int = 4                 # best N copied unchanged
    tournament_k: int = 3          # tournament selection size
    crossover_rate: float = 0.7    # uniform crossover probability
    mutation_rate: float = 0.08    # per-gene mutation probability
    mutation_sigma: float = 0.25   # gaussian step
    weight_clip: float = 4.0       # keeps weights ESP32/fixed-point friendly
    seed: int = 42


@dataclass
class GAResult:
    best_genome: np.ndarray
    best_fitness: float
    history: list[float] = field(default_factory=list)


def evolve(net: Net, fitness_fn, cfg: GAConfig = GAConfig(), log=print,
           on_generation=None) -> GAResult:
    """on_generation(gen, champion_genome) is called once per generation (e.g. for validation)."""
    rng = np.random.default_rng(cfg.seed)
    pop = rng.normal(0, 0.5, size=(cfg.pop_size, net.genome_size))
    best_g, best_f, history = None, -np.inf, []

    for gen in range(cfg.generations):
        fit = np.array([fitness_fn(g) for g in pop])
        order = np.argsort(fit)[::-1]
        if fit[order[0]] > best_f:
            best_f, best_g = float(fit[order[0]]), pop[order[0]].copy()
        history.append(float(fit[order[0]]))
        if on_generation:
            on_generation(gen, pop[order[0]])
        if log and (gen % 10 == 0 or gen == cfg.generations - 1):
            log(f"gen {gen:3d}  best {fit[order[0]]:+.4f}  mean {fit.mean():+.4f}")

        def pick():
            idx = rng.choice(cfg.pop_size, cfg.tournament_k, replace=False)
            return pop[idx[np.argmax(fit[idx])]]

        new = [pop[i].copy() for i in order[:cfg.elite]]
        while len(new) < cfg.pop_size:
            a, b = pick(), pick()
            child = np.where(rng.random(net.genome_size) < 0.5, a, b) \
                if rng.random() < cfg.crossover_rate else a.copy()
            mask = rng.random(net.genome_size) < cfg.mutation_rate
            child[mask] += rng.normal(0, cfg.mutation_sigma, mask.sum())
            new.append(np.clip(child, -cfg.weight_clip, cfg.weight_clip))
        pop = np.array(new)

    return GAResult(best_g, best_f, history)


# ------------------------------------------------------------ persistence ----
def save_weights(path: str, net: Net, genome: np.ndarray, meta: dict | None = None):
    with open(path, "w") as f:
        json.dump({"topology": net.topology, "genome": genome.tolist(), "meta": meta or {}}, f, indent=1)


def load_weights(path: str) -> tuple[Net, np.ndarray, dict]:
    with open(path) as f:
        d = json.load(f)
    return Net(d["topology"]), np.array(d["genome"], dtype=float), d.get("meta", {})


def export_c_header(path: str, net: Net, genome: np.ndarray, name: str = "TRADER_GENOME"):
    """Dump weights as a C array for the ESP32 shared library."""
    vals = ", ".join(f"{v:.6f}f" for v in genome)
    topo = ", ".join(str(t) for t in net.topology)
    with open(path, "w") as f:
        f.write(f"// Auto-generated. Topology: {{{topo}}}\n#pragma once\n")
        f.write(f"static const int {name}_TOPOLOGY[] = {{{topo}}};\n")
        f.write(f"static const float {name}[{net.genome_size}] = {{{vals}}};\n")


# ------------------------------------------------------------------ voting ----
def vote(net: Net, genomes: list[np.ndarray], X: np.ndarray) -> np.ndarray:
    """Several nets vote on every candle. BUY or SELL only when MORE THAN HALF agree,
    otherwise HOLD. One lucky net can't trade on its own, so the group is harder to overfit
    than any single member ("agree-to-switch" rule).
    """
    acts = np.stack([net.act(g, X) for g in genomes])          # (n_nets, n_candles)
    half = len(genomes) / 2
    out = np.full(X.shape[0], 1)                                # HOLD
    out[(acts == 0).sum(axis=0) > half] = 0                     # BUY
    out[(acts == 2).sum(axis=0) > half] = 2                     # SELL
    return out
