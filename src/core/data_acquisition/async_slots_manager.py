"""
This file is part of ShopWise2, an open-source multi-region, multi-store
price-comparison and product-search engine.

Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.

Original ShopWise2 repository: https://github.com/Mohamad1234567891/ShopWise2

Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:
    https://www.youtube.com/@ALShajaraComputerScienceInstit

Licensed under the Mozilla Public License 2.0 with Additional Attribution
Terms — see the LICENSE file.
"""

import asyncio
import heapq
from contextlib import asynccontextmanager

from src.constants import constants


class AsyncSlotsManager:
    """Manages Slots Asynchronously, while limiting the amount of slots that can be used
    at a time, when all slots are occupied, new tasks are added to a waiting list"""

    def __init__(self, max_slots):
        self.free = max_slots
        self.waiting = []  # heap of tuples (priority, arrival number, future)
        self.arrivals = 0

    @asynccontextmanager
    async def use_slot(self, priority=constants.NOW):
        """Tries to use a free slot, there is no free slots available it puts it into a
        waiting list and order it according to its priority(the smaller the number the
        higher the priority), if two elements have the same priority the element that
        arrived first will be first on the waiting list.

        priority: an int variable signifying the priority, the smaller it is the higher
            the priority.
        """

        if self.free > 0 and not self.waiting:
            self.free -= 1
        else:
            future = asyncio.get_running_loop().create_future()
            self.arrivals += 1
            heapq.heappush(self.waiting, (priority, self.arrivals, future))
            try:
                await future  # wait until this future's(task's) turn
            except asyncio.CancelledError:
                if future.done() and not future.cancelled():
                    # the slot was handed over just as this task was cancelled, here we
                    # skip it
                    self.release()
                else:
                    # Still waiting in the queue: mark the future as cancelled
                    # so release() skips it. Without this, release() hands the
                    # slot to a dead task and that slot is leaked forever,
                    # which eventually deadlocks the whole app.
                    future.cancel()
                raise
        try:
            yield  # start doing the task
        finally:
            self.release()

    def release(self):
        """Starts the next task that is waiting, if there is no task waiting, it gives
        back a slot."""

        while self.waiting:
            future = heapq.heappop(self.waiting)[2]
            if (
                not future.done()
            ):  # if the future was not canceled, if it was we skip it.
                # release the future (set it to done), this will allow its belonging
                # task to run
                future.set_result(True)
                return

        self.free += 1
