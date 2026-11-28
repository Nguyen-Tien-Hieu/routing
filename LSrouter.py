
####################################################
# LSrouter.py
# Name:
# HUID:
#####################################################

import json
import heapq
import itertools

from router import Router
from packet import Packet


class LSrouter(Router):

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)

        self.heartbeat_time = heartbeat_time
        self.last_time = 0

        self.neighbors = {}
        self.link_state = {}
        self.sequence_numbers = {}
        self.sequence_number = 0

        self.forwarding_table = {}

        self.link_state[self.addr] = {}

    def broadcast_link_state(self, exclude_port=None):
        self.sequence_number += 1

        own_links = {
            endpoint: cost
            for endpoint, cost in self.neighbors.values()
        }

        self.link_state[self.addr] = own_links
        self.sequence_numbers[self.addr] = self.sequence_number

        content = json.dumps({
            "origin": self.addr,
            "sequence": self.sequence_number,
            "links": own_links
        })

        for port, (endpoint, cost) in self.neighbors.items():
            if port == exclude_port:
                continue

            packet = Packet(
                Packet.ROUTING,
                self.addr,
                endpoint,
                content
            )
            self.send(port, packet)

    def update_forwarding_table(self):
        self.forwarding_table = {}

        counter = itertools.count()
        distances = {self.addr: 0}
        visited = set()

        queue = [(0, next(counter), self.addr, None)]

        while queue:
            distance, _, node, first_port = heapq.heappop(queue)

            if node in visited:
                continue

            visited.add(node)

            if node != self.addr and first_port is not None:
                self.forwarding_table[node] = first_port

            for neighbor, cost in self.link_state.get(node, {}).items():
                if neighbor in visited:
                    continue

                if node == self.addr:
                    next_port = None

                    for port, (endpoint, link_cost) in self.neighbors.items():
                        if endpoint == neighbor:
                            next_port = port
                            break

                    if next_port is None:
                        continue
                else:
                    next_port = first_port

                new_distance = distance + cost

                if new_distance < distances.get(neighbor, float("inf")):
                    distances[neighbor] = new_distance

                    heapq.heappush(
                        queue,
                        (
                            new_distance,
                            next(counter),
                            neighbor,
                            next_port
                        )
                    )

    def handle_packet(self, port, packet):

        if packet.is_traceroute:
            next_port = self.forwarding_table.get(packet.dst_addr)

            if next_port is not None:
                self.send(next_port, packet)

            return

        if not packet.is_routing:
            return

        try:
            data = json.loads(packet.content)

            origin = data["origin"]
            sequence = data["sequence"]
            links = data["links"]

        except (ValueError, TypeError, KeyError):
            return

        if origin == self.addr:
            return

        if sequence <= self.sequence_numbers.get(origin, -1):
            return

        self.sequence_numbers[origin] = sequence
        self.link_state[origin] = links

        self.update_forwarding_table()

        self.broadcast_packet(packet.content, exclude_port=port)

    def broadcast_packet(self, content, exclude_port=None):
        for out_port, (endpoint, cost) in self.neighbors.items():
            if out_port == exclude_port:
                continue

            packet = Packet(
                Packet.ROUTING,
                self.addr,
                endpoint,
                content
            )

            self.send(out_port, packet)

    def handle_new_link(self, port, endpoint, cost):

        self.neighbors[port] = (endpoint, cost)

        self.link_state[self.addr] = {
            neighbor: link_cost
            for neighbor, link_cost in self.neighbors.values()
        }

        self.update_forwarding_table()
        self.broadcast_link_state()

    def handle_remove_link(self, port):

        if port in self.neighbors:
            del self.neighbors[port]

        self.link_state[self.addr] = {
            neighbor: link_cost
            for neighbor, link_cost in self.neighbors.values()
        }

        self.update_forwarding_table()
        self.broadcast_link_state()

    def handle_time(self, time_ms):

        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast_link_state()

    def __repr__(self):
        return f"LSrouter(addr={self.addr})"
