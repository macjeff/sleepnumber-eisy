# Third-party notices (Sleep Number plugin)

This plugin's own code is MIT licensed (see LICENSE.md). It talks to the SleepIQ cloud through the
open-source library below, which is installed from PyPI when the plugin is installed (see requirements.txt).

1. asyncsleepiq, Copyright (c) 2022 Keilin Bickar
   https://github.com/kbickar/asyncsleepiq
   License: MIT (full text below). The library is installed as a separate package; its code is not copied
   into this plugin.

Reference projects: while this plugin was being developed, the following public projects were read to
understand how the SleepIQ service behaves. None of them publishes a license file on GitHub (checked
2026-11-23), and no files from them are included in this plugin.
   - https://github.com/technicalpickles/sleepyq
   - https://github.com/DeeeeLAN/homebridge-sleepiq
   - https://github.com/erichelgeson/sleepiq
   - https://github.com/natecj/sleepiq-php

This plugin is an independent work. It is not made, endorsed or supported by Sleep Number or any related
company. The SleepIQ interface it uses is unofficial and may stop working if Sleep Number changes it.

---------------------------------------------------------------------------------------------
## MIT License (asyncsleepiq)
---------------------------------------------------------------------------------------------
MIT License

Copyright (c) 2022 Keilin Bickar

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
