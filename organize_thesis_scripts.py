#!/usr/bin/env python3
"""Organize 39 existing thesis scripts without changing calculation logic.

Run in the repository root:
    python organize_thesis_scripts.py             # dry run, no writes
    python organize_thesis_scripts.py --apply     # migrate after preflight
Based on GitHub main commit 42fe0853c5cb810a6722ffbf29c0b35af553bd57.
No Git staging, commits, pushes, or data files are modified.
"""
from __future__ import annotations

import argparse
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MANIFEST = \
{'analyze_seasonal_traits.py': {'destination': 'scripts/analysis/analyze_seasonal_traits.py',
                                'before': '2083a896e29d250bbae7a9a9c8e483d70bf7a7503422b289a0f20776b1d6d01c',
                                'after': 'aa10dd910d5a4c38a394e91368d993514a1960fb02398df75ce3fc55edcb8944',
                                'hunks': [(1,
                                           2,
                                           ['Run from repository root: python analyze_seasonal_traits.py\n'],
                                           ['Run from repository root: python '
                                            'scripts/analysis/analyze_seasonal_traits.py\n']),
                                          (18,
                                           19,
                                           ['ROOT = Path(__file__).resolve().parent\n'],
                                           ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'analyze_step2_founder_placement.py': {'destination': 'scripts/analysis/analyze_step2_founder_placement.py',
                                        'before': 'a4474e3ee37fd0256a4bf5df2bb2962d24e4a5ee0385987de3c14b7b410e81bf',
                                        'after': '382eb0615a77746e8d0a9b22f93a111ea4021ed4616ede45e1a1f399f4c58695',
                                        'hunks': [(3,
                                                   4,
                                                   ['  python analyze_step2_founder_placement.py '
                                                    '--experiment-dir results/experiments/EXPERIMENT_NAME '
                                                    '--config configs/default.yaml\n'],
                                                   ['  python '
                                                    'scripts/analysis/analyze_step2_founder_placement.py '
                                                    '--experiment-dir results/experiments/EXPERIMENT_NAME '
                                                    '--config configs/default.yaml\n']),
                                                  (13,
                                                   13,
                                                   [],
                                                   ['import sys\n',
                                                    '\n',
                                                    '_project_root = Path(__file__).resolve().parents[2]\n',
                                                    'if str(_project_root) not in sys.path:\n',
                                                    '    sys.path.insert(0, str(_project_root))\n',
                                                    '\n',
                                                    'ROOT = Path(__file__).resolve().parents[2]\n']),
                                                  (154,
                                                   155,
                                                   ['    ap.add_argument("--config", type=Path, '
                                                    'default=Path("configs/default.yaml"),\n'],
                                                   ['    ap.add_argument("--config", type=Path, default=ROOT '
                                                    '/ "configs/default.yaml",\n'])]},
 'check_no_exchange_traits.py': {'destination': 'scripts/diagnostics/check_no_exchange_traits.py',
                                 'before': 'a14c20eda8d5e159641a72f9fbdf57569fabcae6a1dca5bc8fc3c71fff9a8af9',
                                 'after': '0e94271b2d7c76fa15def377b887488dbaa65575e8de66965f4c462ed5306e45',
                                 'hunks': [(2, 2, [], ['\n', 'ROOT = Path(__file__).resolve().parents[2]\n']),
                                           (5,
                                            6,
                                            ['root = Path("results/experiments/main_experiment_20")\n'],
                                            ['root = ROOT / "results/experiments/main_experiment_20"\n'])]},
 'create_profile_config.py': {'destination': 'scripts/diagnostics/create_profile_config.py',
                              'before': 'a83efd0a4361575fa2af3b10ff5aa127218495732a3e01b212cc033586f7251e',
                              'after': 'e17f8d4945bc171eb9fe69e553c3902eecfe1e9893885442c1ad97d742192ec2',
                              'hunks': [(2, 2, [], ['\n', 'ROOT = Path(__file__).resolve().parents[2]\n']),
                                        (4,
                                         5,
                                         ['source = Path("configs/default.yaml")\n'],
                                         ['source = ROOT / "configs/default.yaml"\n']),
                                        (13,
                                         14,
                                         ['output = Path("results/profile_config.yaml")\n'],
                                         ['output = ROOT / "results/profile_config.yaml"\n'])]},
 'export_section6_1_data.py': {'destination': 'scripts/analysis/export_section6_1_data.py',
                               'before': 'c227ec91b1f96724428b9002ea31cf782c771ebb06f465c7777b24fea681b28c',
                               'after': 'd280b8e6f59980c05cc9b1bf586bff72e8cdafcb77ef8ae4783f6d9888835d63',
                               'hunks': [(1,
                                          1,
                                          [],
                                          ['\n',
                                           'ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (3,
                                          6,
                                          ['root = Path(\n',
                                           '    "results/thesis_analysis/main_experiment_20/daily_by_seed"\n',
                                           ')\n'],
                                          ['root = ROOT / '
                                           '"results/thesis_analysis/main_experiment_20/daily_by_seed"\n']),
                                         (38,
                                          39,
                                          ['output = Path("section6_1_daily_by_seed.csv.gz")\n'],
                                          ['output = DATA_ROOT / "section6_1_daily_by_seed.csv.gz"\n'])]},
 'export_section6_2_data.py': {'destination': 'scripts/analysis/export_section6_2_data.py',
                               'before': '6c86a942bf1d555e0f8acb4a9b6b3b44d4e9bf3db20447a97b3ebdc5252a7d33',
                               'after': '037df12fcc189d376c55900121ff7195f6ec223323ddfae147b9165c65885944',
                               'hunks': [(1,
                                          1,
                                          [],
                                          ['\n',
                                           'ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (3,
                                          6,
                                          ['root = Path(\n',
                                           '    "results/thesis_analysis/main_experiment_20/daily_by_seed"\n',
                                           ')\n'],
                                          ['root = ROOT / '
                                           '"results/thesis_analysis/main_experiment_20/daily_by_seed"\n']),
                                         (75,
                                          76,
                                          ['output = Path("section6_2_daily_by_seed.csv.gz")\n'],
                                          ['output = DATA_ROOT / "section6_2_daily_by_seed.csv.gz"\n'])]},
 'export_section6_3_data.py': {'destination': 'scripts/analysis/export_section6_3_data.py',
                               'before': '37a3f4794583cb83b0eabbb769de4b74d1666718f22b375ede803e368a51eca1',
                               'after': 'ae1831f1ad7f28148f615200acbe63448030df0bd880190d0e82d35c6bbff31a',
                               'hunks': [(10,
                                          11,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (20,
                                          21,
                                          ['OUTPUT = ROOT / "section6_3_daily_by_seed.csv.gz"\n'],
                                          ['OUTPUT = DATA_ROOT / "section6_3_daily_by_seed.csv.gz"\n'])]},
 'export_section6_4_data.py': {'destination': 'scripts/analysis/export_section6_4_data.py',
                               'before': 'e4f8ada88fd47571c7a8ac4c472d2bc28c2ff74cd46d4a985f3ba9bdf281b3ef',
                               'after': 'bc480cb729e344ceaa0f0f71703d19e2ccda60789d32a7b463e782cb7bc71cc8',
                               'hunks': [(7,
                                          8,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (9,
                                          10,
                                          ['OUTPUT = ROOT / "section6_4_daily_by_seed.csv.gz"\n'],
                                          ['OUTPUT = DATA_ROOT / "section6_4_daily_by_seed.csv.gz"\n'])]},
 'export_section6_5_data_v2.py': {'destination': 'scripts/analysis/export_section6_5_data_v2.py',
                                  'before': '318832ef95322b4a0740d3cefa4a79efd6a429e11ec76bfee8b53c8c400a9ba3',
                                  'after': '3a0e94bc5eacd9ae4dbb33db16a488516a7f963b519b58471cf64f372c01311c',
                                  'hunks': [(7,
                                             8,
                                             ['ROOT = Path(__file__).resolve().parent\n'],
                                             ['ROOT = Path(__file__).resolve().parents[2]\n',
                                              '# Use the released data directory when installed. Existing '
                                              'root-level data\n',
                                              '# remain usable until the data migration is complete.\n',
                                              'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                              'if not DATA_ROOT.is_dir():\n',
                                              '    DATA_ROOT = ROOT\n']),
                                            (69,
                                             70,
                                             ['    '
                                              "p.add_argument('--output',type=Path,default=ROOT/'section6_5_daily_by_seed.csv.gz')\n"],
                                             ['    '
                                              "p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_5_daily_by_seed.csv.gz')\n"])]},
 'export_section6_5_offspring.py': {'destination': 'scripts/analysis/export_section6_5_offspring.py',
                                    'before': '79065298f8457a426cfa0fcaa8ce56126ca9b699e0a640f27128426251d72840',
                                    'after': 'f8d2f79f9d25e1908502f9e8242b3c17919ce604463b417c180b9314f3eb2d29',
                                    'hunks': [(10,
                                               11,
                                               ['ROOT=Path(__file__).resolve().parent\n'],
                                               ['ROOT = Path(__file__).resolve().parents[2]\n',
                                                '# Use the released data directory when installed. Existing '
                                                'root-level data\n',
                                                '# remain usable until the data migration is complete.\n',
                                                'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                'if not DATA_ROOT.is_dir():\n',
                                                '    DATA_ROOT = ROOT\n']),
                                              (137,
                                               138,
                                               ['    '
                                                "p.add_argument('--output-dir',type=Path,default=ROOT)\n"],
                                               ['    '
                                                "p.add_argument('--output-dir',type=Path,default=DATA_ROOT)\n"])]},
 'export_section6_6_data.py': {'destination': 'scripts/analysis/export_section6_6_data.py',
                               'before': '34603c26a73d4322f9a028e93ab70a7c94f24ace55985879c5b6723c749c4e39',
                               'after': '172ded01ab8e7cceea474d91c17137d5d50aa7f5562047c0859fd0035e4553af',
                               'hunks': [(9,
                                          10,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (129,
                                          130,
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=ROOT/'section6_6_data.zip')\n"],
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_6_data.zip')\n"])]},
 'export_section6_7_data.py': {'destination': 'scripts/analysis/export_section6_7_data.py',
                               'before': '4ceda76c2cfa5e922d7b16f0cf8ee3bfd9c7f4d1f82c7486f58f6a52d7712cb4',
                               'after': 'da33c2cef4c653fcefa25312dc8d4e82b5d1406616efd6113b29ac6fbfdc0cdc',
                               'hunks': [(2,
                                          3,
                                          ['Put this file in the repository root alongside '
                                           'export_section6_8_data.py.\n'],
                                          ['Keep this file alongside export_section6_8_data.py in '
                                           'scripts/analysis/.\n']),
                                         (8,
                                          8,
                                          [],
                                          ['import sys\n',
                                           '\n',
                                           '_project_root = Path(__file__).resolve().parents[2]\n',
                                           'if str(_project_root) not in sys.path:\n',
                                           '    sys.path.insert(0, str(_project_root))\n']),
                                         (15,
                                          16,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (257,
                                          258,
                                          ["    out=(args.output or ROOT/('section6_7_offspring_data.zip' if "
                                           'args.offspring else\n'],
                                          ['    out=(args.output or '
                                           "DATA_ROOT/('section6_7_offspring_data.zip' if args.offspring "
                                           'else\n'])]},
 'export_section6_8_data.py': {'destination': 'scripts/analysis/export_section6_8_data.py',
                               'before': 'a0aaaf04772d5d3eb6ce90c9d8c4197bd1076a00e02bd81c673b664b07c524f9',
                               'after': '64f171df81d74bd2e3d65d2701478902ebb5962dec84300db8160312a85828a6',
                               'hunks': [(4,
                                          4,
                                          [],
                                          ['import sys\n',
                                           '\n',
                                           '_project_root = Path(__file__).resolve().parents[2]\n',
                                           'if str(_project_root) not in sys.path:\n',
                                           '    sys.path.insert(0, str(_project_root))\n']),
                                         (11,
                                          12,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (309,
                                          310,
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=ROOT/'section6_8_data.zip')\n"],
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_8_data.zip')\n"])]},
 'export_section6_9_data.py': {'destination': 'scripts/analysis/export_section6_9_data.py',
                               'before': '4572febf1018f772a28517e99352c6d9398fb1678c2dc67e06caf3c1480edd41',
                               'after': '89afedf30033ee1606ac8d8c5aef55422e384107761dd103152a38a8911f86bc',
                               'hunks': [(4,
                                          4,
                                          [],
                                          ['import sys\n',
                                           '\n',
                                           '_project_root = Path(__file__).resolve().parents[2]\n',
                                           'if str(_project_root) not in sys.path:\n',
                                           '    sys.path.insert(0, str(_project_root))\n']),
                                         (11,
                                          12,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n',
                                           '# Use the released data directory when installed. Existing '
                                           'root-level data\n',
                                           '# remain usable until the data migration is complete.\n',
                                           'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                           'if not DATA_ROOT.is_dir():\n',
                                           '    DATA_ROOT = ROOT\n']),
                                         (388,
                                          389,
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=ROOT/'section6_9_data.zip')\n"],
                                          ['    '
                                           "p.add_argument('--output',type=Path,default=DATA_ROOT/'section6_9_data.zip')\n"])]},
 'plot_appendix_b.py': {'destination': 'scripts/figures/plot_appendix_b.py',
                        'before': '08e06bf5afe474839599207da1279643a604b16828fb01e738dfc68f8f02297c',
                        'after': 'f345de30a2abb2dd4b00abf99957d802bbddde6f7459d4e379bc4ea4497bcbd0',
                        'hunks': [(2,
                                   3,
                                   ['Place this script in the repository root. No simulation, raw lineage '
                                    'logs, or\n'],
                                   ['Run this script from the repository root. No simulation, raw lineage '
                                    'logs, or\n']),
                                  (5,
                                   7,
                                   ['    python plot_appendix_b.py\n',
                                    '    python plot_appendix_b.py --input-dir PATH --output-dir PATH\n'],
                                   ['    python scripts/figures/plot_appendix_b.py\n',
                                    '    python scripts/figures/plot_appendix_b.py --input-dir PATH '
                                    '--output-dir PATH\n']),
                                  (8,
                                   9,
                                   ["Inputs (under --input-dir, default: this script's directory):\n"],
                                   ['Inputs (under --input-dir, default: data/thesis_inputs or legacy '
                                    'repository root):\n']),
                                  (39,
                                   40,
                                   ['ROOT = Path(__file__).resolve().parent\n'],
                                   ['ROOT = Path(__file__).resolve().parents[2]\n',
                                    '# Use the released data directory when installed. Existing root-level '
                                    'data\n',
                                    '# remain usable until the data migration is complete.\n',
                                    'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                    'if not DATA_ROOT.is_dir():\n',
                                    '    DATA_ROOT = ROOT\n']),
                                  (148,
                                   148,
                                   [],
                                   ['            ROOT / '
                                    '"results/thesis_analysis/main_experiment_20/last_year_by_seed.csv",\n']),
                                  (543,
                                   544,
                                   ['    p.add_argument("--input-dir", type=Path, default=ROOT)\n'],
                                   ['    p.add_argument("--input-dir", type=Path, default=DATA_ROOT)\n'])]},
 'plot_appendix_grid_search.py': {'destination': 'scripts/figures/plot_appendix_grid_search.py',
                                  'before': '37474dfb16f61dea6fbf3d3663cd7abd7099a7015a30fe9876ecd154209f4586',
                                  'after': 'd3663db05181175deeb971ab44396ab6713a1e1a6f5fc92b3beec0731317e903',
                                  'hunks': [(1,
                                             2,
                                             ['Run from project root: python plot_appendix_grid_search.py '
                                              '--input "data/grid_summary(2).csv"\n'],
                                             ['Run from project root: python '
                                              'scripts/figures/plot_appendix_grid_search.py --input '
                                              '"data/grid_summary256.csv"\n']),
                                            (5,
                                             5,
                                             [],
                                             ['\n', 'ROOT = Path(__file__).resolve().parents[2]\n']),
                                            (23,
                                             25,
                                             ["    parser.add_argument('--input', type=Path, "
                                              "default=Path('data/grid_summary(2).csv'))\n",
                                              "    parser.add_argument('--output', type=Path, "
                                              "default=Path('results/thesis_figures'))\n"],
                                             ["    default_input = ROOT / 'data/grid_summary(2).csv'\n",
                                              '    if not default_input.is_file():\n',
                                              "        default_input = ROOT / 'data/grid_summary256.csv'\n",
                                              "    parser.add_argument('--input', type=Path, "
                                              'default=default_input)\n',
                                              "    parser.add_argument('--output', type=Path, default=ROOT / "
                                              "'results/thesis_figures')\n"])]},
 'plot_baseline_population_dynamics.py': {'destination': 'scripts/figures/plot_baseline_population_dynamics.py',
                                          'before': '49d3d5101c2afd9ce59dcdda6391d59f145f9f0e3712e84900c3695e4363f0df',
                                          'after': 'c2c832da41231d9468aedc404b98809e405d92d05ad7cd90f6255e52a28fb3a7',
                                          'hunks': [(7,
                                                     8,
                                                     ['ROOT = Path(__file__).resolve().parent\n'],
                                                     ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_grid_search_main_effects.py': {'destination': 'scripts/figures/plot_grid_search_main_effects.py',
                                      'before': 'd0bb20f6be6c033a8f9e57703179980f55f3433f1bb5f07c31af497854a35c0d',
                                      'after': '28781c1a832643c2673139ff1a43c632e010d2f58fe3f04b4ef9576b45073753',
                                      'hunks': [(11,
                                                 12,
                                                 ['ROOT = Path(__file__).resolve().parent\n'],
                                                 ['ROOT = Path(__file__).resolve().parents[2]\n']),
                                                (14,
                                                 14,
                                                 [],
                                                 ['if not INPUT_FILE.is_file():\n',
                                                  '    INPUT_FILE = ROOT / "data" / '
                                                  '"grid_summary256.csv"\n'])]},
 'plot_initial_placement_regions.py': {'destination': 'scripts/figures/plot_initial_placement_regions.py',
                                       'before': '6d2059179225ccaf242a1f823a320a3cfc24d4db9eadfb42f5592dfb696bfd3f',
                                       'after': 'c9e764d324a161769e48a1abb8a49c0ca4ff06eed42cd573b338003929e5d8c4',
                                       'hunks': [(1,
                                                  1,
                                                  [],
                                                  ['import sys\n',
                                                   '\n',
                                                   '_project_root = Path(__file__).resolve().parents[2]\n',
                                                   'if str(_project_root) not in sys.path:\n',
                                                   '    sys.path.insert(0, str(_project_root))\n']),
                                                 (23,
                                                  24,
                                                  ['ROOT = Path(__file__).resolve().parent\n'],
                                                  ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_lifespan_distribution.py': {'destination': 'scripts/figures/plot_lifespan_distribution.py',
                                   'before': '53246f5ef4b0ea7f78e7fb57def75df375aff3c013b081df598f6544407861dc',
                                   'after': 'b81b6ef0238593fb1e8c4bca5d192571866f512769f55bfca9f4b5e04057438a',
                                   'hunks': [(9,
                                              10,
                                              ['ROOT = Path(__file__).resolve().parent\n'],
                                              ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_memory_weight_sensitivity.py': {'destination': 'scripts/figures/plot_memory_weight_sensitivity.py',
                                       'before': 'bc4dead7ebaf38402a5dc240c084d6f3122285bfae029c92780fab756f3de083',
                                       'after': '4fa4f3c7ed778b28073177dd4b904faf21fbc69542b31fae33ff0d981fd53a33',
                                       'hunks': [(10,
                                                  11,
                                                  ['ROOT = Path(__file__).resolve().parent\n'],
                                                  ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_monthly_primary_production.py': {'destination': 'scripts/figures/plot_monthly_primary_production.py',
                                        'before': '6443199cb85067f7c8e80806bee2f479d8e48dd4bfeecdb0c11cd4bea850fe6f',
                                        'after': '58c38deaf937c80aebd2282de3d4f640522db05bee8aa106503357bb1e0a310e',
                                        'hunks': [(11,
                                                   12,
                                                   ['ROOT = Path(__file__).resolve().parent\n'],
                                                   ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_parameter_candidate_reproduction_age.py': {'destination': 'scripts/figures/plot_parameter_candidate_reproduction_age.py',
                                                  'before': '00d6eb9eb42007f1bf15bb685d5b269cb1d4fd990026e753e15d17da8e61a122',
                                                  'after': '93ef4e1661c21cfa42dc6621407e1815cd4dc36e02da91366d164744248b91eb',
                                                  'hunks': [(6,
                                                             7,
                                                             ['ROOT = Path(__file__).resolve().parent\n'],
                                                             ['ROOT = '
                                                              'Path(__file__).resolve().parents[2]\n'])]},
 'plot_seasonal_food.py': {'destination': 'scripts/figures/plot_seasonal_food.py',
                           'before': '0db6fa595308a267a576a21065be88053d16a0b3063e18578864fe59162c9201',
                           'after': 'c0ab72368d7f7fd690c0f029c48b9fa38ac9fe11c13a0ad5b1e48af14ca2479d',
                           'hunks': [(8,
                                      9,
                                      ['ROOT = Path(__file__).resolve().parent\n'],
                                      ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'plot_seasonal_thesis_figures.py': {'destination': 'scripts/figures/plot_seasonal_thesis_figures.py',
                                     'before': '540481521f2fa932a041313c0d0b6527b165c0a37fc20f9d29a921f954706ab4',
                                     'after': '157334649c2fd3f42298b6447a0fc0ec99bea179c1d859c50f883ea2e63e0e18',
                                     'hunks': [(2,
                                                3,
                                                ['Run from repository root: python '
                                                 'plot_seasonal_thesis_figures.py\n'],
                                                ['Run from repository root: python '
                                                 'scripts/figures/plot_seasonal_thesis_figures.py\n']),
                                               (17,
                                                18,
                                                ['ROOT = Path(__file__).resolve().parent\n'],
                                                ['ROOT = Path(__file__).resolve().parents[2]\n']),
                                               (349,
                                                350,
                                                ['        '
                                                 'paths=[ROOT/"results"/PROJ,ROOT/(PROJ+".zip"),ROOT/"results"/PROJ/(PROJ+".zip")]\n'],
                                                ['        '
                                                 'paths=[ROOT/"data"/"thesis_inputs"/(PROJ+".zip"),ROOT/"results"/PROJ,ROOT/(PROJ+".zip"),ROOT/"results"/PROJ/(PROJ+".zip")]\n'])]},
 'plot_section6_1_population.py': {'destination': 'scripts/figures/plot_section6_1_population.py',
                                   'before': '4f03aff59fecb93c0b37ebdb95dc939f6e4d1d89b0b2a68c658aafe5c3caaf1c',
                                   'after': '6aa61d1b59f86027a7be0a3501b0f23282e4cb9ab1a3214d0558e8b30c19bd17',
                                   'hunks': [(11,
                                              12,
                                              ['ROOT = Path(__file__).resolve().parent\n'],
                                              ['ROOT = Path(__file__).resolve().parents[2]\n',
                                               '# Use the released data directory when installed. Existing '
                                               'root-level data\n',
                                               '# remain usable until the data migration is complete.\n',
                                               'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                               'if not DATA_ROOT.is_dir():\n',
                                               '    DATA_ROOT = ROOT\n']),
                                             (161,
                                              162,
                                              ['                        default=ROOT / '
                                               "'section6_1_daily_by_seed.csv.gz')\n"],
                                              ['                        default=DATA_ROOT / '
                                               "'section6_1_daily_by_seed.csv.gz')\n"])]},
 'plot_section6_2_encounter.py': {'destination': 'scripts/figures/plot_section6_2_encounter.py',
                                  'before': '1baee273781d5968b703e8eb1e841ca947d1aafbb4fa8d6fcc52c6f92b26acac',
                                  'after': '69dc7f21a1a8489a1f85dbe483eba5e8e911b2dd3aef9cd383e5b67340736c9e',
                                  'hunks': [(15,
                                             16,
                                             ['ROOT = Path(__file__).resolve().parent\n'],
                                             ['ROOT = Path(__file__).resolve().parents[2]\n',
                                              '# Use the released data directory when installed. Existing '
                                              'root-level data\n',
                                              '# remain usable until the data migration is complete.\n',
                                              'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                              'if not DATA_ROOT.is_dir():\n',
                                              '    DATA_ROOT = ROOT\n']),
                                            (17,
                                             18,
                                             ['INPUT_CSV = ROOT / "section6_2_daily_by_seed.csv.gz"\n'],
                                             ['INPUT_CSV = DATA_ROOT / '
                                              '"section6_2_daily_by_seed.csv.gz"\n'])]},
 'plot_section6_3_exchange.py': {'destination': 'scripts/figures/plot_section6_3_exchange.py',
                                 'before': '23b4a7ae96fd34e80b6646c5d1d4e0e76b2d81b18e4f641e95e0f16939c9c135',
                                 'after': '6ac31b6d0b831e1219fa9806deb3ecda260a75eca66365efb75af035854fce2a',
                                 'hunks': [(2,
                                            3,
                                            ['Run from the repository root: python '
                                             'plot_section6_3_exchange.py\n'],
                                            ['Run from the repository root: python '
                                             'scripts/figures/plot_section6_3_exchange.py\n']),
                                           (17,
                                            19,
                                            ['ROOT = Path(__file__).resolve().parent\n',
                                             "INPUT_CSV = ROOT / 'section6_3_daily_by_seed.csv.gz'\n"],
                                            ['ROOT = Path(__file__).resolve().parents[2]\n',
                                             '# Use the released data directory when installed. Existing '
                                             'root-level data\n',
                                             '# remain usable until the data migration is complete.\n',
                                             'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                             'if not DATA_ROOT.is_dir():\n',
                                             '    DATA_ROOT = ROOT\n',
                                             'INPUT_CSV = DATA_ROOT / '
                                             "'section6_3_daily_by_seed.csv.gz'\n"])]},
 'plot_section6_4_traits_v2.py': {'destination': 'scripts/figures/plot_section6_4_traits_v2.py',
                                  'before': '6355820ac426a1a95f520827ce7f56175b55ee53d888ce15cf9b40ebf086d486',
                                  'after': '51ca7fabf8efc6c33fb5ba4edad5946438aebdd2076da6923a1bf69ffdde2fb0',
                                  'hunks': [(14,
                                             16,
                                             ['ROOT = Path(__file__).resolve().parent\n',
                                              "INPUT_CSV = ROOT / 'section6_4_daily_by_seed.csv.gz'\n"],
                                             ['ROOT = Path(__file__).resolve().parents[2]\n',
                                              '# Use the released data directory when installed. Existing '
                                              'root-level data\n',
                                              '# remain usable until the data migration is complete.\n',
                                              'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                              'if not DATA_ROOT.is_dir():\n',
                                              '    DATA_ROOT = ROOT\n',
                                              'INPUT_CSV = DATA_ROOT / '
                                              "'section6_4_daily_by_seed.csv.gz'\n"])]},
 'plot_section6_5_behavior_offspring.py': {'destination': 'scripts/figures/plot_section6_5_behavior_offspring.py',
                                           'before': '944e2df5c927e7082423bac075eaac28b09edc17b7f2ce8d72fd5a324d0888ea',
                                           'after': '9dd34de30856059fe096f077a1bd9a590f43b7d9e51290da338c79cf45ff74d7',
                                           'hunks': [(1,
                                                      2,
                                                      ['Run at repository root: python '
                                                       'plot_section6_5_behavior_offspring.py\n'],
                                                      ['Run at repository root: python '
                                                       'scripts/figures/plot_section6_5_behavior_offspring.py\n']),
                                                     (16,
                                                      17,
                                                      ['ROOT = Path(__file__).resolve().parent\n'],
                                                      ['ROOT = Path(__file__).resolve().parents[2]\n',
                                                       '# Use the released data directory when installed. '
                                                       'Existing root-level data\n',
                                                       '# remain usable until the data migration is '
                                                       'complete.\n',
                                                       'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                       'if not DATA_ROOT.is_dir():\n',
                                                       '    DATA_ROOT = ROOT\n']),
                                                     (40,
                                                      41,
                                                      ['    d = '
                                                       "pd.read_csv(ROOT/'section6_5_daily_by_seed.csv.gz',usecols=K+['period','year','day_of_year','alive_steps','food_respawn_rate']+TRAITS+BEHAV)\n"],
                                                      ['    d = '
                                                       "pd.read_csv(DATA_ROOT/'section6_5_daily_by_seed.csv.gz',usecols=K+['period','year','day_of_year','alive_steps','food_respawn_rate']+TRAITS+BEHAV)\n"]),
                                                     (51,
                                                      52,
                                                      ['    '
                                                       "o=pd.read_csv(ROOT/'section6_5_offspring_by_seed.csv.gz')\n"],
                                                      ['    '
                                                       "o=pd.read_csv(DATA_ROOT/'section6_5_offspring_by_seed.csv.gz')\n"])]},
 'plot_section6_6_diversity_lineage.py': {'destination': 'scripts/figures/plot_section6_6_diversity_lineage.py',
                                          'before': '9ac6a2abfc6d432c2ed7c0355e551c86cacd47f3b5e643a4db979bf96874f4d6',
                                          'after': 'fa13a154519756e0c9ede665de967dcd2b04d5f746b0d2f1a2e4475aa744085b',
                                          'hunks': [(1,
                                                     2,
                                                     ['Run at repository root: python '
                                                      'plot_section6_6_diversity_lineage.py\n'],
                                                     ['Run at repository root: python '
                                                      'scripts/figures/plot_section6_6_diversity_lineage.py\n']),
                                                    (16,
                                                     17,
                                                     ['ROOT=Path(__file__).resolve().parent\n'],
                                                     ['ROOT = Path(__file__).resolve().parents[2]\n',
                                                      '# Use the released data directory when installed. '
                                                      'Existing root-level data\n',
                                                      '# remain usable until the data migration is '
                                                      'complete.\n',
                                                      'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                      'if not DATA_ROOT.is_dir():\n',
                                                      '    DATA_ROOT = ROOT\n']),
                                                    (100,
                                                     101,
                                                     ['    p=argparse.ArgumentParser(description=__doc__); '
                                                      "p.add_argument('--input',type=Path,default=ROOT/'section6_6_data.zip'); "
                                                      "p.add_argument('--output-dir',type=Path,default=ROOT/'results'/'thesis_figures'); "
                                                      'args=p.parse_args(); out=args.output_dir; '
                                                      'out.mkdir(parents=True,exist_ok=True); style()\n'],
                                                     ['    p=argparse.ArgumentParser(description=__doc__); '
                                                      "p.add_argument('--input',type=Path,default=DATA_ROOT/'section6_6_data.zip'); "
                                                      "p.add_argument('--output-dir',type=Path,default=ROOT/'results'/'thesis_figures'); "
                                                      'args=p.parse_args(); out=args.output_dir; '
                                                      'out.mkdir(parents=True,exist_ok=True); style()\n'])]},
 'plot_section6_6_diversity_lineage_v2.py': {'destination': 'scripts/figures/plot_section6_6_diversity_lineage_v2.py',
                                             'before': '61cabe3f6eebaa4c4a3aa0a6475b9b064d6f048849b192cb3a045c03b228150b',
                                             'after': '1a833a65e20704911ef8e35dde2d42a9fcc7e0cf4d3f20fbd37deb877f0fd444',
                                             'hunks': [(1,
                                                        2,
                                                        ['Run at repository root: python '
                                                         'plot_section6_6_diversity_lineage.py\n'],
                                                        ['Run at repository root: python '
                                                         'scripts/figures/plot_section6_6_diversity_lineage_v2.py\n']),
                                                       (16,
                                                        17,
                                                        ['ROOT=Path(__file__).resolve().parent\n'],
                                                        ['ROOT = Path(__file__).resolve().parents[2]\n',
                                                         '# Use the released data directory when installed. '
                                                         'Existing root-level data\n',
                                                         '# remain usable until the data migration is '
                                                         'complete.\n',
                                                         'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                         'if not DATA_ROOT.is_dir():\n',
                                                         '    DATA_ROOT = ROOT\n']),
                                                       (100,
                                                        101,
                                                        ['    '
                                                         'p=argparse.ArgumentParser(description=__doc__); '
                                                         "p.add_argument('--input',type=Path,default=ROOT/'section6_6_data.zip'); "
                                                         "p.add_argument('--output-dir',type=Path,default=ROOT/'results'/'thesis_figures'); "
                                                         'args=p.parse_args(); out=args.output_dir; '
                                                         'out.mkdir(parents=True,exist_ok=True); style()\n'],
                                                        ['    '
                                                         'p=argparse.ArgumentParser(description=__doc__); '
                                                         "p.add_argument('--input',type=Path,default=DATA_ROOT/'section6_6_data.zip'); "
                                                         "p.add_argument('--output-dir',type=Path,default=ROOT/'results'/'thesis_figures'); "
                                                         'args=p.parse_args(); out=args.output_dir; '
                                                         'out.mkdir(parents=True,exist_ok=True); '
                                                         'style()\n'])]},
 'plot_section6_7_resource_supply.py': {'destination': 'scripts/figures/plot_section6_7_resource_supply.py',
                                        'before': 'f817bbbdbc6d2851ef7ad32446aae35611bed0dfd8846e8405b167e21b984f81',
                                        'after': 'ca520ee49d2395fcf53b1b6a73cf00f25ae8039c3ea4f7a2adde58617b06c2d9',
                                        'hunks': [(1,
                                                   2,
                                                   ['Place this script and both section6_7_*_data.zip '
                                                    'archives in the repo root.\n'],
                                                   ['Place both section6_7_*_data.zip archives in '
                                                    'data/thesis_inputs (or the legacy repository root).\n']),
                                                  (5,
                                                   7,
                                                   ['    python plot_section6_7_resource_supply.py\n',
                                                    '    python plot_section6_7_resource_supply.py '
                                                    '--supplementary --pdf\n'],
                                                   ['    python '
                                                    'scripts/figures/plot_section6_7_resource_supply.py\n',
                                                    '    python '
                                                    'scripts/figures/plot_section6_7_resource_supply.py '
                                                    '--supplementary --pdf\n']),
                                                  (20,
                                                   21,
                                                   ['ROOT = Path(__file__).resolve().parent\n'],
                                                   ['ROOT = Path(__file__).resolve().parents[2]\n',
                                                    '# Use the released data directory when installed. '
                                                    'Existing root-level data\n',
                                                    '# remain usable until the data migration is complete.\n',
                                                    'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                    'if not DATA_ROOT.is_dir():\n',
                                                    '    DATA_ROOT = ROOT\n']),
                                                  (460,
                                                   461,
                                                   ['    '
                                                    'p.add_argument("--input-dir",type=Path,default=ROOT)\n'],
                                                   ['    '
                                                    'p.add_argument("--input-dir",type=Path,default=DATA_ROOT)\n'])]},
 'plot_section6_8_patch_structure.py': {'destination': 'scripts/figures/plot_section6_8_patch_structure.py',
                                        'before': '3a5b3f510e4c9a5839959d3fddb5c3b95a2d2c330ff69dab5ebe487d4a71b31c',
                                        'after': 'c7e02e42da18d2760416bbe1503700d22e533d267476c6690a2d089691398b7e',
                                        'hunks': [(4,
                                                   4,
                                                   [],
                                                   ['\n',
                                                    'ROOT = Path(__file__).resolve().parents[2]\n',
                                                    '# Use the released data directory when installed. '
                                                    'Existing root-level data\n',
                                                    '# remain usable until the data migration is complete.\n',
                                                    'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                    'if not DATA_ROOT.is_dir():\n',
                                                    '    DATA_ROOT = ROOT\n']),
                                                  (123,
                                                   124,
                                                   ['    '
                                                    "p=argparse.ArgumentParser();p.add_argument('--input-dir',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--output-dir',type=Path,default=Path('results/thesis_figures'));args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=True)\n"],
                                                   ['    '
                                                    "p=argparse.ArgumentParser();p.add_argument('--input-dir',type=Path,default=DATA_ROOT);p.add_argument('--output-dir',type=Path,default=ROOT/'results/thesis_figures');args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=True)\n"])]},
 'plot_section6_8_patch_structure_v2.py': {'destination': 'scripts/figures/plot_section6_8_patch_structure_v2.py',
                                           'before': '93c05d3a7f85a72216b74c2f955e484f3e44e16a6716c2d8ac5afb193b5e988c',
                                           'after': '1dbd9576e7eb881c31759a1e170ca49f99c0884a810c356e5ff24583c72dc29c',
                                           'hunks': [(4,
                                                      4,
                                                      [],
                                                      ['\n',
                                                       'ROOT = Path(__file__).resolve().parents[2]\n',
                                                       '# Use the released data directory when installed. '
                                                       'Existing root-level data\n',
                                                       '# remain usable until the data migration is '
                                                       'complete.\n',
                                                       'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                       'if not DATA_ROOT.is_dir():\n',
                                                       '    DATA_ROOT = ROOT\n']),
                                                     (128,
                                                      129,
                                                      ['    '
                                                       "p=argparse.ArgumentParser();p.add_argument('--input-dir',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--output-dir',type=Path,default=Path('results/thesis_figures'));args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=True)\n"],
                                                      ['    '
                                                       "p=argparse.ArgumentParser();p.add_argument('--input-dir',type=Path,default=DATA_ROOT);p.add_argument('--output-dir',type=Path,default=ROOT/'results/thesis_figures');args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=True)\n"])]},
 'plot_section6_9_initial_placement_v2.py': {'destination': 'scripts/figures/plot_section6_9_initial_placement_v2.py',
                                             'before': 'b94ffc8a1d5273e0d75c4ed89ad8430a64e10ea2d991b1f289855fa6c8ce0df9',
                                             'after': '8009bcc43a8e4eeff8eca15f20f52ed09ca985e742b4c72ed7c131871b84bfdf',
                                             'hunks': [(8,
                                                        8,
                                                        [],
                                                        ['\n',
                                                         'ROOT = Path(__file__).resolve().parents[2]\n',
                                                         '# Use the released data directory when installed. '
                                                         'Existing root-level data\n',
                                                         '# remain usable until the data migration is '
                                                         'complete.\n',
                                                         'DATA_ROOT = ROOT / "data" / "thesis_inputs"\n',
                                                         'if not DATA_ROOT.is_dir():\n',
                                                         '    DATA_ROOT = ROOT\n']),
                                                       (366,
                                                        368,
                                                        ['    '
                                                         "pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('--root',type=Path,default=Path(__file__).resolve().parent);pa.add_argument('--output-dir',type=Path,default=None)\n",
                                                         '    '
                                                         'args=pa.parse_args();root=args.root.resolve();out=(args.output_dir '
                                                         'or '
                                                         "root/'results/thesis_figures').resolve();out.mkdir(parents=True,exist_ok=True)\n"],
                                                        ['    '
                                                         "pa=argparse.ArgumentParser(description=__doc__);pa.add_argument('--root',type=Path,default=DATA_ROOT);pa.add_argument('--output-dir',type=Path,default=None)\n",
                                                         '    '
                                                         'args=pa.parse_args();root=args.root.resolve();out=(args.output_dir '
                                                         'or '
                                                         "ROOT/'results/thesis_figures').resolve();out.mkdir(parents=True,exist_ok=True)\n"])]},
 'save_food_distribution.py': {'destination': 'scripts/figures/save_food_distribution.py',
                               'before': 'e2b8b9e0cdd3ba955baaee038660ec116b248e224228112fb69f597eeecc943e',
                               'after': '1b8846880f6dcc2a8a275b14490136a8479699e17b6dad4b911d1a27db7711f3',
                               'hunks': [(1,
                                          1,
                                          [],
                                          ['import sys\n',
                                           '\n',
                                           '_project_root = Path(__file__).resolve().parents[2]\n',
                                           'if str(_project_root) not in sys.path:\n',
                                           '    sys.path.insert(0, str(_project_root))\n']),
                                         (10,
                                          11,
                                          ['ROOT = Path(__file__).resolve().parent\n'],
                                          ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'save_initial_frames.py': {'destination': 'scripts/figures/save_initial_frames.py',
                            'before': '08ead4dacbee4e3045559b5e9240966f1b414155e2713f321de25b07549857d9',
                            'after': 'c33997ba4ad669b9df0fed31b9f227015f4f7fa4b008a8b18f6477f53c36ecfe',
                            'hunks': [(2,
                                       2,
                                       [],
                                       ['import sys\n',
                                        '\n',
                                        '_project_root = Path(__file__).resolve().parents[2]\n',
                                        'if str(_project_root) not in sys.path:\n',
                                        '    sys.path.insert(0, str(_project_root))\n']),
                                      (11,
                                       12,
                                       ['ROOT = Path(__file__).resolve().parent\n'],
                                       ['ROOT = Path(__file__).resolve().parents[2]\n'])]},
 'test_live_visualizer.py': {'destination': 'scripts/diagnostics/test_live_visualizer.py',
                             'before': '6a531a3d9d64d73c4546bbf44f49799974acaabad80516f8935ecc3908756e1b',
                             'after': 'ca73c3a6598db12c960635aecf805b9b4d88a4f777a40c88d4427231a8bd393b',
                             'hunks': [(7,
                                        8,
                                        ['sys.path.insert(0, str(Path(__file__).parent / "src"))\n'],
                                        ['sys.path.insert(0, str(Path(__file__).resolve().parents[2] / '
                                         '"src"))\n']),
                                       (20,
                                        21,
                                        ['    config_path = Path(__file__).parent / "configs" / '
                                         '"default.yaml"\n'],
                                        ['    config_path = Path(__file__).resolve().parents[2] / "configs" '
                                         '/ "default.yaml"\n']),
                                       (53,
                                        54,
                                        ['    config_path = Path(__file__).parent / "configs" / '
                                         '"default.yaml"\n'],
                                        ['    config_path = Path(__file__).resolve().parents[2] / "configs" '
                                         '/ "default.yaml"\n']),
                                       (76,
                                        77,
                                        ['    config_path = Path(__file__).parent / "configs" / '
                                         '"default.yaml"\n'],
                                        ['    config_path = Path(__file__).resolve().parents[2] / "configs" '
                                         '/ "default.yaml"\n']),
                                       (90,
                                        91,
                                        ['    output_path = Path(__file__).parent / "results" / '
                                         '"test_simulation.mp4"\n'],
                                        ['    output_path = Path(__file__).resolve().parents[2] / "results" '
                                         '/ "test_simulation.mp4"\n']),
                                       (111,
                                        112,
                                        ['    config_path = Path(__file__).parent / "configs" / '
                                         '"default.yaml"\n'],
                                        ['    config_path = Path(__file__).resolve().parents[2] / "configs" '
                                         '/ "default.yaml"\n'])]}}

def normalized(raw: bytes) -> str:
    return raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def digest(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def convert(raw: bytes, entry: dict) -> bytes:
    original = normalized(raw)
    if digest(original) != entry["before"]:
        raise ValueError("content differs from the verified GitHub source")
    lines = original.splitlines(keepends=True)
    for i, j, old, new in reversed(entry["hunks"]):
        if lines[i:j] != old:
            raise ValueError("patch context mismatch")
        lines[i:j] = new
    changed = "".join(lines)
    if digest(changed) != entry["after"]:
        raise ValueError("edited content hash mismatch")
    ast.parse(changed)
    # Preserve the original BOM and CRLF convention when present.
    if b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b""):
        changed = changed.replace("\n", "\r\n")
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    return changed.encode(encoding)


def git_value(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace",
    )
    return result.stdout.strip()


def exists(path: Path) -> bool:
    return os.path.lexists(path)


def check_parents(root: Path, path: Path) -> None:
    for parent in path.parents:
        if parent == root:
            break
        if exists(parent) and (parent.is_symlink() or not parent.is_dir()):
            raise ValueError(f"unsafe destination parent: {parent}")


def preflight(root: Path):
    errors, plan, migrated = [], [], []
    for name, entry in MANIFEST.items():
        src = root / name
        dst = root / entry["destination"]
        try:
            check_parents(root, dst)
            if src.is_symlink() or dst.is_symlink():
                raise ValueError("symbolic link is not supported")
            if not exists(src):
                if dst.is_file() and digest(normalized(dst.read_bytes())) == entry["after"]:
                    migrated.append(name)
                    continue
                raise ValueError("source missing (and verified destination not found)")
            if not src.is_file():
                raise ValueError("source is not a regular file")
            if exists(dst):
                raise ValueError("destination already exists; refusing to overwrite")
            raw = src.read_bytes()
            changed = convert(raw, entry)
            plan.append((src, dst, raw, changed))
        except (OSError, ValueError, UnicodeError, SyntaxError) as exc:
            errors.append(f"{name}: {exc}")
    if migrated and len(migrated) != len(MANIFEST):
        errors.append("Mixed migrated and original files; inspect manually before continuing.")
    return plan, migrated, errors


def apply(root: Path, git_dir: Path, plan):
    # Keep an exact byte-for-byte backup outside the tracked working tree.
    backup_root = git_dir / "thesis_script_migration_backups"
    backup_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-")
    backup = Path(tempfile.mkdtemp(prefix=stamp, dir=backup_root))
    for src, dst, raw, changed in plan:
        (backup / src.name).write_bytes(raw)
    (backup / "migration.json").write_text(
        json.dumps({src.name: str(dst.relative_to(root)) for src, dst, _, _ in plan},
                   indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Backup: {backup}", flush=True)
    created, removed = [], []
    try:
        # First create all new files, without ever overwriting an existing one.
        for src, dst, raw, changed in plan:
            check_parents(root, dst)
            if src.is_symlink() or src.read_bytes() != raw:
                raise RuntimeError(f"Source changed during migration: {src.name}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open("xb") as f:
                created.append((dst, changed))
                f.write(changed)
            if dst.read_bytes() != changed:
                raise RuntimeError(f"Destination verification failed: {dst}")
        # Delete the originals only when every destination is in place.
        for src, dst, raw, changed in plan:
            if src.is_symlink() or src.read_bytes() != raw:
                raise RuntimeError(f"Source changed during migration: {src.name}")
            if dst.is_symlink() or dst.read_bytes() != changed:
                raise RuntimeError(f"Destination changed during migration: {dst}")
            src.unlink()
            removed.append((src, raw))
    except BaseException:
        print("Migration interrupted. Attempting rollback.", file=sys.stderr)
        rollback_errors = []
        for src, raw in reversed(removed):
            try:
                with src.open("xb") as f:
                    f.write(raw)
            except OSError as exc:
                rollback_errors.append(f"Restore {src}: {exc}")
        for dst, changed in reversed(created):
            try:
                if dst.is_symlink() or dst.read_bytes() != changed:
                    rollback_errors.append(f"Left unexpected destination untouched: {dst}")
                else:
                    dst.unlink()
            except OSError as exc:
                rollback_errors.append(f"Remove {dst}: {exc}")
        if rollback_errors:
            print("\n".join(rollback_errors), file=sys.stderr)
        print(f"Original backups retained at: {backup}", file=sys.stderr)
        raise
    print(f"Migration completed: {len(plan)} files")
    print("Nothing staged. Review git status before staging.")
    print("Existing data files and simulation sources were not changed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="Perform migration; default is a read-only preview.")
    parser.add_argument("--root", type=Path, default=Path.cwd(),
                        help="Repository root (default: current directory).")
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        if Path(git_value(root, "rev-parse", "--show-toplevel")).resolve() != root:
            raise ValueError("Run from the Git repository root.")
        if not (root / "src" / "simulation.py").is_file() or not (root / "configs" / "default.yaml").is_file():
            raise ValueError("This does not look like daphnia_evolution_sim.")
        git_dir = Path(git_value(root, "rev-parse", "--absolute-git-dir")).resolve()
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Repository: {root}")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN (no changes)'}")
    plan, migrated, errors = preflight(root)
    unknown = sorted(p.name for p in root.glob("*.py")
                     if p.name not in MANIFEST and p.name != Path(__file__).name)
    if unknown:
        print("Unrecognized Python files (left untouched):")
        for name in unknown:
            print(f"  {name}")
    if errors:
        print("Preflight PASSED for", len(plan), "of", len(MANIFEST), "original files.")
        print("Preflight FAILED. No files changed.")
        for item in errors:
            print(f"  {item}")
        return 1
    if len(migrated) == len(MANIFEST):
        print("All 39 scripts have already been migrated and verified.")
        return 0
    for src, dst, _, _ in plan:
        print(f"  {src.name} -> {dst.relative_to(root).as_posix()}")
    print(f"Preflight PASSED: {len(plan)} files.")
    if (root / "data" / "thesis_inputs").is_dir():
        print("NOTE: data/thesis_inputs already exists. It takes precedence over root-level thesis archives.")
    if not args.apply:
        print("No files changed. Run with --apply only after reviewing this list.")
        return 0
    try:
        apply(root, git_dir, plan)
    except (OSError, RuntimeError, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
