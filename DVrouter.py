
####################################################
# DVrouter.py
# Name:
# HUID:
#####################################################

import json

from router import Router
from packet import Packet


class DVrouter(Router):

    INF = 1000000000

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)

        self.heartbeat_time = heartbeat_time
        self.last_time = 0

        # port -> (neighbor address, link cost)
        self.neighbors = {}

        # port -> neighbor distance vector
        self.neighbor_vectors = {}

        # Destination -> minimum distance
        self.distance_vector = {self.addr: 0}

        # Destination -> outgoing port
        self.forwarding_table = {}

    def calculate_routes(self):
        new_distances = {self.addr: 0}
        new_forwarding = {}

        for port, (neighbor, cost) in self.neighbors.items():
            if cost < new_distances.get(neighbor, self.INF):
                new_distances[neighbor] = cost
                new_forwarding[neighbor] = port

            vector = self.neighbor_vectors.get(port, {})

            for destination, distance in vector.items():
                if destination == self.addr:
                    continue

                if distance >= self.INF:
                    continue

                total_cost = cost + distance

                if total_cost < new_distances.get(destination, self.INF):
                    new_distances[destination] = total_cost
                    new_forwarding[destination] = port

        changed = (
            new_distances != self.distance_vector
            or new_forwarding != self.forwarding_table
        )

        self.distance_vector = new_distances
        self.forwarding_table = new_forwarding

        return changed

    def broadcast_distance_vector(self):
        for port, (neighbor, cost) in self.neighbors.items():

            advertised_vector = {}

            for destination, distance in self.distance_vector.items():

                # Poison reverse
                if self.forwarding_table.get(destination) == port:
                    advertised_vector[destination] = self.INF
                else:
                    advertised_vector[destination] = distance

            content = json.dumps({
                "origin": self.addr,
                "vector": advertised_vector
            })

            packet = Packet(
                Packet.ROUTING,
                self.addr,
                neighbor,
                content
            )

            self.send(port, packet)

    def handle_packet(self, port, packet):

        if packet.is_traceroute:
            next_port = self.forwarding_table.get(packet.dst_addr)

            if next_port is not None:
                self.send(next_port, packet)

            return

        if not packet.is_routing:
            return

        if port not in self.neighbors:
            return

        try:
            data = json.loads(packet.content)
            vector = data["vector"]

            if not isinstance(vector, dict):
                return

            vector = {
                destination: float(distance)
                for destination, distance in vector.items()
            }

        except (ValueError, TypeError, KeyError):
            return

        old_vector = self.neighbor_vectors.get(port)

        if old_vector == vector:
            return

        self.neighbor_vectors[port] = vector

        if self.calculate_routes():
            self.broadcast_distance_vector()

    def handle_new_link(self, port, endpoint, cost):

        self.neighbors[port] = (endpoint, cost)
        self.neighbor_vectors[port] = {endpoint: 0}

        if self.calculate_routes():
            self.broadcast_distance_vector()

    def handle_remove_link(self, port):

        self.neighbors.pop(port, None)
        self.neighbor_vectors.pop(port, None)

        self.calculate_routes()
        self.broadcast_distance_vector()

    def handle_time(self, time_ms):

        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast_distance_vector()

    def __repr__(self):
        return (
            f"DVrouter(addr={self.addr}, "
            f"distance_vector={self.distance_vector})"
        )
