package cores;

import java.util.Objects;

public class Pair<T, U> {
    private T first;
    private U second;

    public Pair(T first, U second) {
        this.first = first;
        this.second = second;
    }

    public T getFirst() {
        return this.first;
    }

    public void setFirst(T first) {
        this.first = first;
    }

    public U getSecond() {
        return this.second;
    }

    public void setSecond(U second) {
        this.second = second;
    }

    public String toString() {
        return "(" + this.first + ", " + this.second + ")";
    }

    public int hashCode() {
        return Objects.hash(new Object[]{this.first, this.second});
    }
}
